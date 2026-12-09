const bufferSeconds = 0.4;
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

export function createLiveBuffer() {
  let latest = 0;
  let running = false;
  let buffering = true;
  let rate = 4;
  let anchorTime = 0;
  let anchorAt = 0;
  const target = () => Math.max(1, rate * bufferSeconds);

  function accept(time, moving, now, firstSample = null) {
    if (firstSample != null || moving !== running || !moving) {
      anchorTime = time;
      anchorAt = now;
      buffering = true;
    } else if (time > latest && now - anchorAt >= 500) {
      const observed = clamp((time - anchorTime) * 1000 / (now - anchorAt), 0.5, 7);
      rate = 0.7 * rate + 0.3 * observed;
      anchorTime = time;
      anchorAt = now;
    }
    latest = time;
    running = moving;
    if (!running) return latest;
    return firstSample == null ? null : Math.max(firstSample, latest - target());
  }

  function speedAt(time) {
    if (!running) return 0;
    const ahead = latest - time;
    if (ahead <= 1e-6) {
      buffering = true;
      return 0;
    }
    if (buffering && ahead + 1e-6 < target()) return 0;
    buffering = false;
    if (ahead < target() / 2) return rate * clamp(ahead / (target() / 2), 0.25, 1);
    return rate * clamp(1 + (ahead - target()) * 0.1, 0.8, 1.25);
  }

  return {accept, speedAt};
}
