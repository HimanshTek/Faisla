// Runs beside the page: turns whatever rate the microphone gives into 16,000 samples a second, in pieces of 32 milliseconds.
registerProcessor("mic", class extends AudioWorkletProcessor {
  constructor() { super(); this.step = sampleRate / 16000; this.at = 0; this.sum = 0; this.count = 0; this.out = new Int16Array(512); this.n = 0; }
  process([[input]]) {
    for (const x of input || []) {
      this.sum += x; this.count++; this.at++;
      if (this.at < this.step) continue;
      this.at -= this.step;
      this.out[this.n++] = Math.max(-1, Math.min(1, this.sum / this.count)) * 32767;
      this.sum = this.count = 0;
      if (this.n === 512) { this.port.postMessage(this.out.buffer, [this.out.buffer]); this.out = new Int16Array(512); this.n = 0; }
    }
    return true;
  }
});
