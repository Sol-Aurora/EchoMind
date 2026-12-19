# EchoMind

[English](README.md) · [版本说明](RELEASE.md) · [架构](ARCHITECTURE.md)

EchoMind 是一款在本机运行的会议助手。录音或导入音频后，可以从会议结论、待办或问答直接跳回原音，核对谁说了什么。

![使用合成录音演示录制、转写、回听和导出](walkthrough.gif)

## 在 Windows 上启动

准备 Python 3.12 和 Git，在 PowerShell 中运行以下命令。

```powershell
git clone https://github.com/Sol-Aurora/EchoMind.git
Set-Location EchoMind
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ECHO_ASR = "tiny"
.\.venv\Scripts\python.exe app.py
```

打开 [本地会议库](http://127.0.0.1:5050)，点击右上角的「中文」。选择「体验示例」即可试用回听，无需先下载模型。真实转写首次使用时需要下载 Whisper 模型，也可将 ECHO_ASR 设为已下载的 CTranslate2 模型目录。

## 从录音到待办

生成笔记或提问时，可查看分析批次、用时和当前批次的逐条预览。取消后保留原笔记。若模型仍在加载，后台可能要等到收到下一段响应才会停止。失败后点「重试」会从头执行原请求。

在当前视图搜索后，按 Enter 跳到下一条匹配，Shift+Enter 返回上一条。跳转不会自动播放录音。

转写时间超过 15 分钟时，播放器用发言分布代替音量波形，仍可拖动定位。AI 分批读取长会议，按简体中文处理繁体转写，保留原始文字和时间戳。

1. 征得参会者同意后，选择「录音」并点击「开始录音」。浏览器会请求麦克风权限。支持 AudioWorklet 时，每约六秒提交一段音频给本机 Whisper，处理繁忙时草稿可能跳段。
2. 点击「停止录音」，可先下载原音备份。「保存并转写」会重新处理完整录音。在服务器接收前关闭页面可能丢失录音。录音约达 62 MiB 时自动停止，导入文件上限为 63 MiB。
3. 在「转写全文」点击铅笔标注说话人。可选的[本地分组模型](README.md#optional-local-voice-grouping)需要另行安装。指定 2～6 个声音，逐一核对建议。发言时间按片段估算。
4. 生成 AI 笔记和问答需安装 [Ollama](https://ollama.com/) 并运行 `ollama pull qwen2.5:1.5b`。选中决策、待办或回答即可回听引用片段。模型可能误判，请核对原话。
5. 在「全部待办」跨会议搜索和勾选任务，点击任务跳到对应的转写片段。重新生成笔记时，仅文字和来源均一致的任务保留完成状态。
6. 可导出 PDF、Word、Markdown 或纯文本，包含笔记与转写全文，不含录音。部分非 Windows 环境需要支持中文字体的 PDF 阅读器。

## 使用边界

适用于本机单用户。服务没有账号认证，请勿直接暴露到公网。会议录音、未完成导入、转写和笔记保存在本机 instance 目录，未做应用层加密。备份前请停止服务。请妥善保管数据库和导出文件。

自动分组无法可靠区分同一转写片段里同时说话的多人。实时草稿、语音转写和 AI 内容都可能有误。请根据实际录音核实重要信息。
