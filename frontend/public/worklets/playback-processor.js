class PlaybackPcmProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._capacity = sampleRate * 30; // 30s ring buffer
    this._ring = new Float32Array(this._capacity);
    this._writeIdx = 0;
    this._readIdx = 0;
    this._available = 0;
    this._prebufferSamples = Math.round(sampleRate * 0.18); // 180ms jitter buffer
    this._priming = true;
    this._drainImmediately = false;
    this._sourceRate = 24000;
    this._resamplePhase = 0;
    this._lastSample = 0;

    this.port.onmessage = (event) => {
      const data = event.data;
      if (!data) return;

      if (data.type === 'flush') {
        this._writeIdx = 0;
        this._readIdx = 0;
        this._available = 0;
        this._priming = true;
        this._drainImmediately = false;
        this._resamplePhase = 0;
        this._lastSample = 0;
        return;
      }

      if (data.type === 'turn_complete') {
        this._drainImmediately = true;
        return;
      }

      if (data.type === 'pcm' && data.buffer) {
        this._drainImmediately = false;
        const int16 = new Int16Array(data.buffer);
        this._enqueueResampled(int16);
      }
    };
  }

  _enqueueResampled(int16) {
    if (int16.length === 0) return;

    if (sampleRate === this._sourceRate) {
      for (let i = 0; i < int16.length; i++) {
        this._pushSample(int16[i] / 32768);
      }
      return;
    }

    const step = this._sourceRate / sampleRate;
    while (this._resamplePhase < int16.length) {
      const idx = Math.floor(this._resamplePhase);
      const frac = this._resamplePhase - idx;
      const s0 = (idx === 0 ? this._lastSample : int16[idx - 1] / 32768);
      const s1 = int16[idx] / 32768;
      this._pushSample(s0 + (s1 - s0) * frac);
      this._resamplePhase += step;
    }
    this._resamplePhase -= int16.length;
    this._lastSample = int16[int16.length - 1] / 32768;
  }

  _pushSample(sample) {
    if (this._available >= this._capacity) {
      this._readIdx = (this._readIdx + 1) % this._capacity;
      this._available--;
    }
    this._ring[this._writeIdx] = sample;
    this._writeIdx = (this._writeIdx + 1) % this._capacity;
    this._available++;
  }

  process(_inputs, outputs) {
    const output = outputs[0];
    if (!output || !output[0]) return true;
    const out = output[0];

    if (this._priming) {
      if (this._available >= this._prebufferSamples || (this._drainImmediately && this._available > 0)) {
        this._priming = false;
      } else {
        out.fill(0);
        return true;
      }
    }

    for (let i = 0; i < out.length; i++) {
      if (this._available > 0) {
        out[i] = this._ring[this._readIdx];
        this._readIdx = (this._readIdx + 1) % this._capacity;
        this._available--;
      } else {
        out[i] = 0;
        this._priming = true;
      }
    }
    return true;
  }
}

registerProcessor('playback-pcm-processor', PlaybackPcmProcessor);
