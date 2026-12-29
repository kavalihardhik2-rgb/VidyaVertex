// LiveTalk microphone capture, running on the browser's audio thread (AudioWorklet).
// Turns the microphone (usually 44.1 or 48 kHz float) into 16 kHz, 16-bit mono PCM frames of 100 ms, which is
// what the speech-translation service expects. Each frame is posted to the page with its loudness for the
// "speaking" indicator. Self-contained on purpose: worklet files cannot share the app's modules.

class VidyaCaptureProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super()
    const o = (options && options.processorOptions) || {}
    this.targetRate = o.targetRate || 16000
    this.frameSamples = o.frameSamples || 1600
    // Input samples per output sample. Each output sample is the average of the input samples it covers
    // (a box filter), which removes most of the high frequencies that would otherwise alias.
    this.ratio = sampleRate / this.targetRate
    this.nextBoundary = this.ratio
    this.consumed = 0
    this.acc = 0
    this.count = 0
    this.last = 0
    this.frame = new Int16Array(this.frameSamples)
    this.filled = 0
    this.sumSquares = 0
  }

  push(value) {
    const v = Math.max(-1, Math.min(1, value))
    this.frame[this.filled++] = v < 0 ? Math.round(v * 0x8000) : Math.round(v * 0x7fff)
    this.sumSquares += v * v
    if (this.filled === this.frameSamples) {
      const pcm = this.frame.buffer
      const level = Math.sqrt(this.sumSquares / this.frameSamples)
      this.port.postMessage({ pcm, level }, [pcm])
      this.frame = new Int16Array(this.frameSamples)
      this.filled = 0
      this.sumSquares = 0
    }
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0]
    if (!channel) return true
    for (let i = 0; i < channel.length; i++) {
      this.acc += channel[i]
      this.count++
      this.consumed++
      while (this.consumed >= this.nextBoundary) {
        const value = this.count ? this.acc / this.count : this.last
        this.last = value
        this.push(value)
        this.acc = 0
        this.count = 0
        this.nextBoundary += this.ratio
      }
    }
    // Keep the counters small so floating-point error never builds up over a long conversation.
    if (this.consumed > 1e6) {
      this.consumed -= 1e6
      this.nextBoundary -= 1e6
    }
    return true
  }
}

registerProcessor('vidya-capture', VidyaCaptureProcessor)
