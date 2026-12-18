// Runs in an AudioWorklet at 16 kHz. Only the draft uses these samples.
class DraftInput extends AudioWorkletProcessor {
  constructor() {
    super();
    this.active = true;
    this.port.onmessage = ({data}) => { this.active = data; };
    this.samples = new Int16Array(6 * sampleRate);
    this.offset = 0;
  }
  process(inputs) {
    const input = inputs[0][0];
    if (!input || !this.active) return true;
    for (const value of input) {
      this.samples[this.offset++] = Math.max(-32768, Math.min(32767, value * 32768));
      if (this.offset === this.samples.length) {
        this.port.postMessage(this.samples.buffer, [this.samples.buffer]);
        this.samples = new Int16Array(6 * sampleRate);
        this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor("draft-input", DraftInput);
