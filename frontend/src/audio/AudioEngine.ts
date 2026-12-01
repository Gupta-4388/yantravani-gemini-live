export type NoiseLevel = 'OFF' | '75dB' | '85dB';

export interface AudioCallbacks {
  onMicPcm: (pcmBuffer: ArrayBuffer, rms: number) => void;
  onSpeechActive?: () => void;
  onSpeechEnd: () => void;
}

/**
 * Coordinates 16 kHz mic capture (with optional procedural CNC ambient noise),
 * client-side VAD silence marking for latency measurement, and 24 kHz playback
 * with an 180 ms jitter buffer and instant barge-in ring-buffer flush.
 */
export class AudioEngine {
  private captureCtx: AudioContext | null = null;
  private playbackCtx: AudioContext | null = null;
  private micStream: MediaStream | null = null;
  private micNode: AudioWorkletNode | null = null;
  private playbackNode: AudioWorkletNode | null = null;
  private noiseGain: GainNode | null = null;
  private noiseMonitorGain: GainNode | null = null;
  private noiseNodes: AudioNode[] = [];
  private noiseLevel: NoiseLevel = 'OFF';

  private isSpeaking = false;
  private lastVoiceTs = 0;
  private readonly speechThreshold = 0.018;
  private readonly silenceHangMs = 450;

  async start(callbacks: AudioCallbacks): Promise<void> {
    if (this.captureCtx || this.playbackCtx) {
      await this.stop();
    }

    this.micStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
      },
    });

    this.captureCtx = new AudioContext();
    await this.captureCtx.audioWorklet.addModule('/worklets/mic-processor.js');

    const micSource = this.captureCtx.createMediaStreamSource(this.micStream);
    const mixer = this.captureCtx.createGain();
    mixer.gain.value = 1.0;

    this.micNode = new AudioWorkletNode(this.captureCtx, 'mic-pcm-processor');
    this.micNode.port.onmessage = (event) => {
      const { pcm, rms } = event.data as { pcm: ArrayBuffer; rms: number };
      const now = performance.now();
      const effectiveThreshold =
        this.noiseLevel === '85dB' ? 0.045 : this.noiseLevel === '75dB' ? 0.03 : this.speechThreshold;

      if (rms >= effectiveThreshold) {
        if (!this.isSpeaking) {
          callbacks.onSpeechActive?.();
        }
        this.isSpeaking = true;
        this.lastVoiceTs = now;
      } else if (this.isSpeaking && now - this.lastVoiceTs >= this.silenceHangMs) {
        this.isSpeaking = false;
        callbacks.onSpeechEnd();
      }
      callbacks.onMicPcm(pcm, rms);
    };

    // Silent sink prevents Chrome from suspending an unconnected AudioWorklet graph
    const silentSink = this.captureCtx.createGain();
    silentSink.gain.value = 0;

    micSource.connect(mixer);
    this._setupShopFloorNoise(this.captureCtx, mixer);
    mixer.connect(this.micNode);
    this.micNode.connect(silentSink);
    silentSink.connect(this.captureCtx.destination);

    this.playbackCtx = new AudioContext({ sampleRate: 24000 });
    await this.playbackCtx.audioWorklet.addModule('/worklets/playback-processor.js');
    this.playbackNode = new AudioWorkletNode(this.playbackCtx, 'playback-pcm-processor');
    this.playbackNode.connect(this.playbackCtx.destination);
  }

  async startPlaybackOnly(): Promise<void> {
    if (this.playbackCtx) return;
    this.playbackCtx = new AudioContext({ sampleRate: 24000 });
    await this.playbackCtx.audioWorklet.addModule('/worklets/playback-processor.js');
    this.playbackNode = new AudioWorkletNode(this.playbackCtx, 'playback-pcm-processor');
    this.playbackNode.connect(this.playbackCtx.destination);
  }

  private _setupShopFloorNoise(ctx: AudioContext, targetMixer: GainNode): void {
    // 2-second looping brown/pink mechanical rumble buffer
    const length = ctx.sampleRate * 2;
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    let lastOut = 0;
    for (let i = 0; i < length; i++) {
      const white = Math.random() * 2 - 1;
      lastOut = (lastOut + 0.04 * white) / 1.04;
      data[i] = lastOut * 2.8;
    }

    const noiseSource = ctx.createBufferSource();
    noiseSource.buffer = buffer;
    noiseSource.loop = true;

    const bandpass = ctx.createBiquadFilter();
    bandpass.type = 'bandpass';
    bandpass.frequency.value = 220;
    bandpass.Q.value = 0.85;

    // Subtle 180 Hz CNC spindle motor hum
    const spindleOsc = ctx.createOscillator();
    spindleOsc.type = 'sawtooth';
    spindleOsc.frequency.value = 180;
    const oscGain = ctx.createGain();
    oscGain.gain.value = 0.25;

    this.noiseGain = ctx.createGain();
    this.noiseGain.gain.value = this._mixGainForLevel(this.noiseLevel);

    this.noiseMonitorGain = ctx.createGain();
    this.noiseMonitorGain.gain.value = this._monitorGainForLevel(this.noiseLevel);

    noiseSource.connect(bandpass);
    bandpass.connect(this.noiseGain);
    spindleOsc.connect(oscGain);
    oscGain.connect(this.noiseGain);

    this.noiseGain.connect(targetMixer);
    this.noiseGain.connect(this.noiseMonitorGain);
    this.noiseMonitorGain.connect(ctx.destination);

    noiseSource.start();
    spindleOsc.start();
    this.noiseNodes = [noiseSource, spindleOsc, bandpass, oscGain, this.noiseGain, this.noiseMonitorGain];
  }

  private _mixGainForLevel(level: NoiseLevel): number {
    if (level === '85dB') return 0.085;
    if (level === '75dB') return 0.038;
    return 0;
  }

  private _monitorGainForLevel(level: NoiseLevel): number {
    if (level === '85dB') return 0.16;
    if (level === '75dB') return 0.08;
    return 0;
  }

  setNoiseLevel(level: NoiseLevel): void {
    this.noiseLevel = level;
    if (this.captureCtx && this.noiseGain && this.noiseMonitorGain) {
      const now = this.captureCtx.currentTime;
      this.noiseGain.gain.setTargetAtTime(this._mixGainForLevel(level), now, 0.05);
      this.noiseMonitorGain.gain.setTargetAtTime(this._monitorGainForLevel(level), now, 0.05);
    }
  }

  enqueuePcm24k(buffer: ArrayBuffer): void {
    if (!this.playbackNode) return;
    const copy = buffer.slice(0);
    this.playbackNode.port.postMessage({ type: 'pcm', buffer: copy }, [copy]);
  }

  markTurnComplete(): void {
    this.playbackNode?.port.postMessage({ type: 'turn_complete' });
  }

  flushPlayback(): void {
    this.playbackNode?.port.postMessage({ type: 'flush' });
  }

  async stop(): Promise<void> {
    this.isSpeaking = false;
    for (const node of this.noiseNodes) {
      try {
        if ('stop' in node && typeof (node as AudioBufferSourceNode).stop === 'function') {
          (node as AudioBufferSourceNode).stop();
        }
        node.disconnect();
      } catch {
        // Ignore already-stopped nodes
      }
    }
    this.noiseNodes = [];
    this.noiseGain = null;
    this.noiseMonitorGain = null;

    if (this.micNode) {
      this.micNode.disconnect();
      this.micNode = null;
    }
    if (this.playbackNode) {
      this.playbackNode.disconnect();
      this.playbackNode = null;
    }
    if (this.micStream) {
      this.micStream.getTracks().forEach((t) => t.stop());
      this.micStream = null;
    }
    if (this.captureCtx) {
      await this.captureCtx.close();
      this.captureCtx = null;
    }
    if (this.playbackCtx) {
      await this.playbackCtx.close();
      this.playbackCtx = null;
    }
  }
}
