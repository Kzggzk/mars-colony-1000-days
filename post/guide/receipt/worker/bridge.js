// SOL 1000: classic, single-purpose local-file Worker. No URL or filename leaves it.
(() => {
  'use strict';
  const CHUNK = 8 * 1024 * 1024;
  let pending = Promise.resolve();

  async function verify(data) {
    const id = data?.id;
    const file = data?.file;
    if (!(file instanceof Blob) || !Number.isSafeInteger(file.size)) {
      self.postMessage({id, error: '请选择可读取的本地文件。'});
      return;
    }
    const total = file.size;
    let loaded = 0;
    self.postMessage({id, loaded, total});
    let hash;
    try {
      hash = await self.hashwasm.createSHA256();
      hash.init();
    } catch {
      self.postMessage({id, error: '浏览器未能加载内置的 WebAssembly 校验器。'});
      return;
    }
    try {
      while (loaded < total) {
        const end = Math.min(total, loaded + CHUNK);
        const bytes = new Uint8Array(await file.slice(loaded, end).arrayBuffer());
        if (bytes.byteLength !== end - loaded) throw Error('short read');
        hash.update(bytes);
        loaded = end;
        if (loaded < total) self.postMessage({id, loaded, total});
      }
      const sha256 = hash.digest('hex');
      if (!/^[a-f0-9]{64}$/.test(sha256)) throw Error('invalid digest');
      self.postMessage({id, loaded, total, sha256});
    } catch {
      self.postMessage({id, error: '文件读取或校验失败。请确认文件完整可读后重新选择。'});
    }
  }
  // Calls posted together use isolated states and run in FIFO order.
  // The owner cancels the active and queued jobs via worker.terminate().
  self.onmessage = ({data}) => {
    pending = pending.then(() => verify(data)).catch(() => {
      self.postMessage({id: data?.id, error: '无法完成文件校验。'});
    });
  };
})();
