# 本地大文件 SHA-256 核对

页面只需内联 `worker.js` 的完整 UTF-8 文本，包含两份上游许可、单项 SHA-256 程序及本地适配器。文件共 22,792 字节。Worker 仅读取调用方传入的文件，结果没有文件名、路径和原始字节。摘要用于和**独立获得的可信清单**逐项核对。若文件和清单同时被替换，单独比对两者无法确认发布者身份。

## 接入

例如在构建时把完整文件原文放入 `<script type="text/plain" id="sha-worker">` 元素，主程序用如下方式调用。

```js
const text = document.getElementById('sha-worker').textContent
const url = URL.createObjectURL(new Blob([text], {type:'text/javascript'}))
const worker = new Worker(url)
URL.revokeObjectURL(url)
worker.onmessage = ({data}) => {
  if (data.id !== jobId) return
  if ('error' in data) return reportFailure(data.error)
  if ('sha256' in data) return compareExpected(data.sha256)
  showProgress(data.loaded, data.total)
}
worker.onerror = () => reportFailure('核对器无法启动')
worker.postMessage({id:jobId, file:selectedFile})
```

- 采用经典 Worker。请求为 `{id,file}`，其中 `file` 是浏览器的 File 或 Blob。任务按提交顺序串行执行。用不同的 `id` 区分任务。
- 首条进度为 `{id,loaded:0,total}`。每次读取最多 8 MiB。成功终态有 `sha256` 字段，值为小写十六进制字符串。空文件请直接判断终态字段，避免用 0 做分母。失败返回 `{id,error}`。
- 取消时先作废旧任务编号，调用 `worker.terminate()`。等待中的任务也随之取消。重新创建 Worker 后从文件开头计算。没有持久化文件、进度或摘要状态。
- 限制内容安全策略时，允许 `worker-src blob:` 和 `script-src 'wasm-unsafe-eval'`，并为页面主程序单独添加可信脚本哈希。可同时设 `connect-src 'none'`。内置的 WebAssembly 程序没有导入项，运行时在本地编译。没有动态 JavaScript 求值和外部依赖加载。

## 来源与再分发

采用 [hash-wasm 4.13.0](https://registry.npmjs.org/hash-wasm/4.13.0) 官方 npm 压缩包中未经修改的 `dist/sha256.umd.min.js`。本地包与登记的 SHA-512 完整性值相符。版本、提交、文件指纹和复核范围见 `source.json`。此处核对发行字节，未从 C 源码重新编译 WebAssembly。

[作者的 MIT 许可](https://github.com/Daninet/hash-wasm/blob/867bb9764fbff6dc4808a54f40e3249f474678f9/LICENSE) 允许保留版权及许可声明后再分发。其[底层 SHA-256 源码声明](https://github.com/Daninet/hash-wasm/blob/867bb9764fbff6dc4808a54f40e3249f474678f9/src/sha256.c) 也允许分发。两份原文都在 `vendor/` 和成品头部。压缩或再打包时须保留这些文本及原署名。

## 离线复验

在本目录运行。第一条只需 Python 标准库，按字节复组并与 `worker.js` 比较。第二条示例需要自备官方 npm 压缩包。省略 `--out` 时复核既有文件。

```sh
python3 -IBS build.py
python3 -IBS build.py --tarball ../hash-wasm-4.13.0.tgz --out ../worker-new.js
```

实机复验需 Node 22+、工程的 playwright-core、本机 Chrome 和原始有字 4K 母版。以下命令在项目根目录执行。可加 `--modules 依赖目录/node_modules` 和 `--chrome 浏览器可执行文件`。收据路径必须全新。

```sh
node post/guide/receipt/worker/check.mjs --master "../赤昼-4K母版.mov" --out "../worker-check.json"
```

本次用 file:// 页面、Blob Worker 和离线 Chrome 进行 18 个样例，覆盖空文件、分块边界、首末字节变化、重复任务、非法输入及真实母版首尾。另对 12,199,141,366 B 母版读到 16 MiB 后取消，无迟到消息。重启后全文件用时 30.148 秒，1,456 条消息，最大进度步长 8,388,608 B。结果与 Node 流式摘要一致。未复制母版。浏览器观测到 0 个外部请求。时间仅代表本机，8 MiB 为每次切片上限，不代表浏览器进程总内存。
