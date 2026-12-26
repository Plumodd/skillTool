---
name: message-reply
description: 回复电商与平台站内私信会话（B 站、淘宝、1688、唯品会、BOSS 直聘），在已打开的聊天会话页拟稿并发送单会话消息。当用户要求回复当前会话、指定联系人、第一条未读或第 N 条会话，或翻译、改写、润色待发回复时使用。触发词：回私信、会话回复、消息回复、找人聊天、reply message。不负责：内容评论区留言（交 comment-reply）；邮件回复（交 email-reply）；试卷表单批量填写（交 form-batch）；未适配站点走 browser。
allowed-tools:
  - Bash
---

# Message Reply

每次只处理一个会话。将完整原请求交给脚本，不在调用前自行解析收件人、拟稿或额外弹卡确认。

## 适用页面

- B站：`message.bilibili.com`，无 hash 或 `#/whisper[/mid…]`，不含 `#/reply`。
- 淘宝：`market.m.taobao.com/app/im/chat/index.html` 或 `/app/im/chat-core/index.html`。
- 1688：`air.1688.com/app/ocms-fusion-components-1688/def_cbu_web_im/index.html` 或 `/app/ocms-fusion-components-1688/def_cbu_web_im_core/index.html`。
- 唯品会：`400.vip.com` 或 `400-pc.vip.com` 的 `/chat-h5/csm/vchat/index.html`。
- BOSS：`www.zhipin.com/web/geek/chat`。

上述页面使用 HTTPS，允许查询参数，除 B站外 hash 不限。侧边栏也支持从这些产品的根域或子域页面调用。

## 主干流程（调用与交接）

- **主 Chat**：先用 browser 打开并核对用户给出的第一个已适配聊天链接，页面已就绪则直接执行脚本。页面就绪后必须交给 message-reply，不沿用通用计划继续回复，交接前不调用 `browser_task_done`。沿用同一任务和 Browser session；显示在侧边栏不等于新建侧边栏请求。
- **用户从侧边栏发起**：在当前绑定页面直接执行脚本，入口或链接限制按返回结果说明。
- **未适配站点**：加载 browser（本轮已激活则继续），按其规则处理原请求。

使用 Bash 执行以下命令，仅将用户本轮输入的完整请求文本作为单个参数传入，保留用户自己写入的链接；不要拼接系统附带的网页引用、页面 URL、快照或自行补充的“目标会话”。`{baseDir}` 替换为 Skill 加载信息中 `Base directory for this skill` 给出的绝对路径：

```bash
node "{baseDir}/scripts/main.mjs" '<用户完整原始请求>'
```

设置 `timeout_ms: 180000`。正确转义路径和参数，保留原文中的引号、美元符号等字符；只执行这一条命令，不用其他工具代替脚本。

## 边界与回退（返回结果处置）

- 仅 `status: handoff` 且 `result: browser_handoff_required` 表示交给 browser 继续原请求，不再次调用本技能。
- 其他结果均结束本次调用，不调查脚本、不重试或改用 browser 补发；用户处理阻塞后可重新发起。
- 纯文本终态逐字回复；若带“只回复用户：”前缀，仅去掉此前缀。例如最终只回复“消息已发送。”或“任务已结束。”。
- 结构化终态按 `message` 说明可操作原因，不输出内部字段或日志，不把失败、取消或未核实改称发送成功。
