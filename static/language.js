const zh = new Map(Object.entries({
  "Vocabulary": "专有名词", "Save vocabulary": "保存词表", "Edit transcript": "修改转写",
  "Save correction": "保存修改", "Edited": "已修改", "Restore original wording": "恢复原始转写",
  "Source edited, review": "原文已修改，请核对",
  "Existing notes that cite this clip will be marked for review.": "引用此片段的已有笔记将标记为待核对。",
  "One name or term per line. Hints apply to future final transcripts and retries on this device. Existing transcripts stay unchanged.": "每行填写一个人名或术语。本机后续的最终转写和重试将参考词表，已有转写保持不变。",
  "Up to 24 terms · 48 characters each · 240 total including separators": "最多 24 项，每项 48 个字符，含分隔符共 240 个字符",
  "Use up to 48 characters per term.": "每项最多 48 个字符。",
  "Use up to 24 terms and 240 characters including separators.": "最多 24 项，含分隔符共 240 个字符。",
  "Vocabulary changed. Reopen it and retry.": "词表已更新，请重新打开后再试。",
  "Enter one line of up to 4000 characters.": "请输入不超过 4000 个字符的单行文字。",
  "Check wording": "建议回听", "Final transcript": "最终转写", "Live draft": "实时草稿",
  "Whisper was unsure about some words. Play a clip to check them.": "部分词语的识别置信度较低，点击片段回听核对。",
  "Spoken language": "录音语言", "Auto-detect": "自动识别",
  "Home": "首页",
  "Select a task to hear its source. Use the checkbox to mark it complete.": "点击待办回听原音，勾选右侧方框标记完成。",
  "Local models": "本地模型", "Installed": "已安装", "Check again": "重新检测",
  "Missing files": "文件缺失", "Checking…": "检测中…", "Offline": "未连接",
  "Not verified": "未验证", "Not installed": "未安装", "Check failed": "检测失败",
  "Review setup": "检查配置", "Tasks completed": "已完成待办",
  "Checks installed files only. No inference or downloads.": "仅检查安装状态，不运行推理或下载模型。",
  "Local files found for transcription.": "已找到用于语音转写的本地文件。",
  "Check the model folder in ECHO_ASR and restart EchoMind.": "请检查 ECHO_ASR 指定的模型目录并重启 EchoMind。",
  "Whisper may download weights on first use.": "首次转写时，Whisper 可能需要下载模型。",
  "Used for AI notes and meeting questions.": "用于生成 AI 笔记和回答会议相关问题。",
  "Start Ollama, then check again. Playback and highlights still work.": "请启动 Ollama 后重新检测。回听和重点摘录仍可使用。",
  "Install this model in Ollama, then check again.": "请在 Ollama 安装此模型后重新检测。",
  "Find a decision, check who owns a task and replay the exact moment it came up.": "查找会议决策、确认待办负责人，点击即可回听当时的讨论。",
  "See a live draft as you speak.": "边录音边查看转写草稿。",
  "Drop a file or browse this device.": "拖入音频或从本机选择文件。",
  "12 seconds · No setup needed": "12 秒体验 · 无需配置",
  "New here? Open the sample and select a highlight to hear the original clip.": "首次使用？打开示例，点击一条重点摘录即可回听原音。",
  "Record": "录音", "Record meeting": "会议录音", "All tasks": "全部待办",
  "Close": "关闭", "Microphone level": "麦克风音量", "Microphone off": "麦克风已关闭",
  "Get permission from everyone before recording. Drafts are processed on this device.": "开始录音前，请征得所有参会者同意。转写草稿仅在本机处理。",
  "Start recording": "开始录音", "Stop recording": "停止录音", "Resume": "继续",
  "Paused": "已暂停", "Recording · Live draft": "录音中 · 实时转写草稿",
  "Download audio": "下载录音", "Save and transcribe": "保存并转写",
  "Waiting for microphone…": "正在等待麦克风授权…", "Finishing recording…": "正在整理录音…",
  "Discard this unsaved recording?": "放弃本次尚未保存的录音？",
  "Draft is behind. Save for a full transcript.": "实时草稿有所延迟，保存后将转写完整录音。",
  "Draft unavailable. Audio is still recording.": "草稿暂不可用，录音仍在继续。",
  "Allow microphone access to record.": "请允许浏览器使用麦克风后重试。",
  "Recording unavailable. Check the microphone and browser.": "录音不可用，请检查麦克风和浏览器支持情况。",
  "Search tasks, owners or meetings": "搜索待办、负责人或会议",
  "Task status": "待办状态", "All": "全部", "Open": "未完成", "Completed": "已完成",
  "No matching tasks": "无匹配待办",
  "Generate AI notes in a meeting to collect tasks here.": "在会议中生成 AI 笔记后，待办会汇总到这里。",
  "Includes notes and the transcript. Keep exported files private.": "包含会议笔记和转写全文，请妥善保管导出文件。",
  "Plain text": "纯文本", "Export failed. Try again.": "导出失败，请重试。",
  "Decisions": "会议决策", "Open questions": "待确认问题", "Key points": "会议要点",
  "Speakers": "说话人",
  "Group voices": "自动分组",
  "Number of voices": "预计说话人数",
  "Label speaker": "标注说话人",
  "Speaker name": "说话人姓名",
  "Save label": "保存标注",
  "Clear to remove label": "留空可移除标注",
  "Apply to matching segments": "同时修改同组片段",
  "Unlabeled": "未标注",
  "Review": "待核对",
  "Voice ": "声音 ",
  "Grouping voices…": "正在按声音分组…",
  "Search all meetings": "搜索全部会议",
  "confirmed · Estimated from segment lengths. Select a row to filter.": "已确认 · 按片段时长估算，点击统计条筛选。",
  "Mark complete": "标为完成",
  "Mark incomplete": "标为未完成",
  "Meeting changed. Reopen it and retry.": "会议已被修改，请重新打开后再试。",
  "Install speaker support or label segments manually.": "请安装说话人分组组件，或点击铅笔手动标注。",
  "Too few distinct clips. Label segments manually.": "可区分的片段不足，请手动标注。",
  "Cannot group voices. Check audio and model.": "无法分组，请检查录音和模型。",
  "Regenerate notes? Only unchanged tasks keep their completion status.": "重新生成笔记？仅原文和来源均未变化的待办会保留完成状态。",
  "Meetings": "会议列表",
  "Stored on this device": "保存在本机",
  "Meeting library": "会议库",
  "Switch theme": "切换主题",
  "Meeting options": "会议选项",
  "Export notes": "导出笔记",
  "Generate AI notes": "生成 AI 笔记",
  "Try the sample": "体验示例",
  "Load sample meeting": "加载示例会议",
  "Drop audio here · WAV, MP3, M4A, OGG, WebM": "拖放音频到此处 · WAV、MP3、M4A、OGG、WebM",
  "No meetings found": "没有匹配的会议",
  "Playback position": "播放位置",
  "Playback speed": "播放速度",
  "Back 5 seconds": "后退 5 秒",
  "Forward 5 seconds": "前进 5 秒",
  "Mute": "静音", "Unmute": "取消静音",
  "Play": "播放", "Pause": "暂停",
  "Audio unavailable": "无法播放音频，请检查文件格式。",
  "Choose a file": "选择文件",
  "Choose one recording": "请一次选择一份录音。",
  "Empty file": "该文件为空，请重新选择。",
  "UNFINISHED IMPORTS": "未完成的导入",
  "Audio stays here until imported or discarded.": "录音将保存在本机，直到导入成功或被丢弃。",
  "Retry / track": "重试 / 查看进度",
  "Discard": "丢弃",
  "Cancel this import and discard its local recording?": "取消导入并丢弃这份本地录音？",
  "MEETINGS": "会议列表",
  "Find a meeting": "搜索会议",
  "Rename": "重命名",
  "Delete": "删除",
  "From audio to evidence.": "从会议结论，回听原话。",
  "Import a recording or load the 12-second sample. Select any note to hear its source.": "导入录音或加载 12 秒示例，点击笔记即可回听对应原音。",
  "Highlights": "重点",
  "Transcript": "转写全文",
  "AI notes": "AI 笔记",
  "Tasks": "待办",
  "Ask": "问答",
  "Question": "问题",
  "Ask about this meeting": "就这场会议提问",
  "Ask AI": "提问",
  "Search this view": "搜索当前内容",
  "Import recording": "导入录音",
  "Meeting title": "会议标题",
  "Use filename": "默认使用文件名",
  "Recording · up to 63 MB": "录音文件 · 最大 63 MB",
  "Whisper runs locally. The first run may download model weights.": "Whisper 在本机运行，首次使用可能需要下载模型。",
  "Cancel": "取消",
  "Transcribe": "开始转写",
  "Generate AI notes to extract tasks. Verify owners and dates against the recording.": "生成 AI 笔记后可查看待办，请回听核对负责人和日期。",
  "Ask a question to find supporting clips.": "输入问题，查找相关录音片段。",
  "Rule-based suggestions · Select a quote to play it.": "根据关键词筛选，点击片段即可回听。",
  "Select a segment to hear the original audio.": "点击片段回听原音。",
  "AI notes may contain mistakes. Select a note to check its source.": "AI 笔记可能有误，点击笔记回听核对。",
  "Task": "待办", "Decision": "决策", "Action": "行动项", "Context": "背景",
  "Note": "笔记", "Source": "来源", "Unassigned": "未指定负责人", "No deadline": "未指定截止日期",
  "No supported answer found.": "未找到有录音依据的回答。",
  "No tasks extracted yet.": "尚未提取到待办。",
  "Generate notes with local Ollama.": "使用本地 Ollama 生成笔记。",
  "No matches. Try the transcript or clear the search.": "没有匹配内容，请查看全文或清空搜索。",
  "Delete this recording, transcript and notes from the library?": "删除这场会议的录音、转写和笔记？",
  "Waveform unavailable": "无法加载波形",
  "Preparing transcript…": "正在准备转写…",
  "Summarizing with local Ollama…": "正在用本地 Ollama 生成笔记…",
  "Looking for evidence…": "正在查找原文…",
  "Enter a question first.": "请先输入问题。",
  "Retry": "重试", "Stopping…": "正在停止…", "Cancelled": "已取消",
  "Live notes": "笔记预览", "Finding evidence": "正在查找依据",
  "Previous match": "上一个匹配项", "Next match": "下一个匹配项",
  "matches": "个匹配项", "Preview": "预览",
  "Cancel failed. Try again.": "取消失败，请重试。",
  "Queued": "排队中", "Loading Whisper": "正在加载 Whisper",
  "Import cancelled.": "已取消导入。",
  "Recording too large": "录音文件过大",
  "Unsupported file format": "不支持此文件格式",
  "Queue full. Try again shortly.": "队列已满，请稍后重试。",
  "Task interrupted. Check the meeting and retry.": "任务中断，请检查会议并重试。",
  "Failed to fetch": "无法连接本地服务，请检查服务并刷新页面。",
  "No usable speech detected.": "没有检测到有效语音。",
  "Cannot transcribe. Check the recording and Whisper model installation.": "无法转写，请检查录音和 Whisper 模型安装。",
  "No supported notes returned. Review the transcript.": "未生成有依据的笔记，请查看转写全文。"
}));

let chinese = false;
try { chinese = localStorage.getItem("language") === "zh-CN"; } catch {}

function tr(text) {
  if (!chinese) return text;
  return zh.get(text) ?? text
    .replace(/^Grouping voices · /, "正在分组 · ")
    .replace(/^Reading transcript · /, "正在分析转写 · ")
    .replace(/^Transcribing · /, "正在转写 · ")
    .replace(/^Request failed /, "请求失败 ")
    .replace(/^Check local Ollama and run (.+), then retry\.$/, "请检查本地 Ollama，运行 $1 后重试。");
}

// Capture only initial template strings. User content is never translated.
const bindings = [];
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
while (walker.nextNode()) {
  const node = walker.currentNode;
  const original = node.data.trim().replace(/\s+/g, " ");
  if (zh.has(original)) bindings.push(() => { node.data = tr(original); });
}
for (const input of document.querySelectorAll("input,button,summary,select,textarea")) {
  for (const key of ["placeholder", "aria-label"]) {
    const original = input.getAttribute(key);
    if (original) bindings.push(() => {
      input.setAttribute(key, tr(original));
      if (key === "aria-label" && input.tagName !== "INPUT") input.title = tr(original);
    });
  }
}
function translateTemplate() {
  document.documentElement.lang = chinese ? "zh-CN" : "en";
  document.title = chinese ? "EchoMind · 会议库" : "EchoMind · Library";
  document.getElementById("language").textContent = chinese ? "English" : "中文";
  bindings.forEach((apply) => apply());
}
