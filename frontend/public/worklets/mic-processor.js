class MicPcmProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._targetRate = 16000;
    this._chunkSize = 512; // 32ms @ 16kHz = 1024 bytes
    this._buffer = new Int16Array(this._chunkSize);
    this._writeIdx = 0;
    this._resamplePos = 0;
    this._prevSample = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) {
      return true;
    }
    const channel = input[0];
    const ratio = sampleRate / this._targetRate;

    // Linear-interpolation downsample from AudioContext sampleRate -> 16kHz
    while (this._resamplePos < channel.length) {
      const idx = Math.floor(this._resamplePos);
      const frac = this._resamplePos - idx;
      const s0 = idx === 0 ? this._prevSample : channel[idx - 1];
      const s1 = channel[idx];
      const interp = s0 + (s1 - s0) * frac;
      const clamped = Math.max(-1, Math.min(1, interp));
      const int16 = clamped < 0 ? Math.round(clamped * 32768) : Math.round(clamped * 32767);

      this._buffer[this._writeIdx++] = int16;
      if (this._writeIdx >= this._chunkSize) {
        let sumSq = 0;
        for (let i = 0; i < this._chunkSize; i++) {
          const norm = this._buffer[i] / 32768;
          sumSq += norm * norm;
        }
        const rms = Math.sqrt(sumSq / this._chunkSize);
        const out = this._buffer.slice(0);
        this.port.postMessage({ pcm: out.buffer, rms }, [out.buffer]);
        this._writeIdx = 0;
      }
      this._resamplePos += ratio;
    }

    this._resamplePos -= channel.length;
    this._prevSample = channel[channel.length - 1];
    return true;
  }
}

registerProcessor('mic-pcm-processor', MicPcmProcessor);
