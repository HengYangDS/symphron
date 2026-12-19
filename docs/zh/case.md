---
subject: docs:zh:case
role: tutorial
state: canonical
relations:
  part_of: docs:zh
---

# 一个完整案例：一条要求，从说出口到被照做

阿宁维护一个小型订单服务，平时用 Claude Code 和 Codex。下文的人、服务和每一句话都是虚构的。文中的投影，是 Symphron 照这个案例的记录和账本实际输出的内容，只把记录的路径缩短了。投影的标签和说明句是英文，这是 Symphron 输出的原样。

阿宁已经装好 Symphron，并把当前的 Claude Code 会话登记进了记录的配置。

## 1. 说出口

周一上午，阿宁分两次提问：

> 2.0 之前别把公开接口改坏了。

> 订单列表加上分页。

每轮结束时，Symphron 把这条消息原样存下。阿宁让 Agent 把两句都记进记录。Agent 把条目写进一份 Markdown 正文，再用 `symphron record init` 登记记录；Symphron 把正文一次性导入条目账本，再重新生成它：

```markdown
## 约束

### C-1 · constraint · active

- Words: 「2.0 之前别把公开接口改坏了。」
- Reading (inference, likely): 2.0 发布之前，响应里的字段不删、不改名、不改类型；可以加新字段。
- Relations: limits T-1.

## 任务

### T-1 · task · active

- Words: 「订单列表加上分页。」
- Relations: limited by C-1.
```

## 2. 第一次投影

阿宁再提问时，Agent 收到：

```text
Record ~/notes/record.md (sha 0ae5a496); 2 items, 0 shortened, 0 cut. Basis is the person's verified words and confirmed readings; act on it. To confirm: act only in ways that can be undone. Read the body for anything shortened or cut.
Precedence when items conflict: an item the person has explicitly withdrawn or replaced no longer counts; among the rest, a decision not to reopen and any safety or credential boundary come first, then the later of two of the person's words, then goals over tasks.
## Basis
- T-1 task: 「订单列表加上分页。」 ⊘C-1
- C-1 constraint: 「2.0 之前别把公开接口改坏了。」
## To confirm
- C-1 reading (not restated): 2.0 发布之前，响应里的字段不删、不改名、不改类型；可以加新字段。
```

两段原话都在阿宁存下的消息里逐字找到了，所以列为依据（Basis）。那条理解是 Agent 自己的，还没给阿宁看过，所以列在待认可（To confirm）下。`⊘C-1` 表示 T-1 受 C-1 约束。开头的两行每次都一样，下文不再列出。

## 3. 一次更正

动响应结构之前，Agent 用 Claude Code 的提问控件问：

> 我这样理解：[C-1 v1] 2.0 发布之前，响应里的字段不删、不改名、不改类型；可以加新字段。对吗？

阿宁没选「认可」也没选「不认可」，而是自己写了一句：

> 改名可以，旧名字在 2.0 之前要一直能用。

这句既不是认可也不是不认可，所以第 1 版被更正。下一次投影保留阿宁的原话，撤下被更正的理解：

```text
## Basis
- T-1 task: 「订单列表加上分页。」 ⊘C-1
- C-1 constraint: 「2.0 之前别把公开接口改坏了。」
## To confirm
```

Agent 用 `symphron item change` 把阿宁这句回答加进 C-1 的原话（它是阿宁在控件里的回复，已经存下，所以能核实），再用 `symphron item read` 改写理解；Symphron 追加新版本并重新生成正文：

```markdown
- Words: 「2.0 之前别把公开接口改坏了。」 「改名可以，旧名字在 2.0 之前要一直能用。」
- Reading (inference, likely): 2.0 发布之前，响应里的字段不删、不改类型；要改名，旧名字必须继续返回同样的值。
```

下一次提问时，Symphron 把新文字存为第 2 版。Agent 用普通消息复述：

> 我这样理解：[C-1 v2] 2.0 发布之前，响应里的字段不删、不改类型；要改名，旧名字必须继续返回同样的值。

阿宁接着发的一条是「认可」。这是 Agent 只复述了一项之后的第一条消息，又以认可的说法开头，所以第 2 版被认可：

```text
## Basis
- T-1 task: 「订单列表加上分页。」 ⊘C-1
- C-1 constraint: 「2.0 之前别把公开接口改坏了。」「改名可以，旧名字在 2.0 之前要一直能用。」
- C-1 reading (confirmed): 2.0 发布之前，响应里的字段不删、不改类型；要改名，旧名字必须继续返回同样的值。
## To confirm
```

投影会把过长的原话和理解截短，用 `[…]` 标出，全文留在正文里；这里的几句都不长，所以没有截。

## 4. 一次压缩

下午，会话的上下文满了，Claude Code 把它压缩。会话重新开始时，Symphron 送来同一份投影，并附一行说明：对话里之前的投影都以这份为准。

分页要返回总数。响应里已有 `total`，Agent 更想叫它 `count`。C-1 认可过的理解就在依据里，所以 Agent 新增 `count`，同时保留 `total`，让它照旧返回同样的值。

## 5. 换一家 Agent

阿宁打开 Codex 审这次改动，从新会话对话记录的文件名里取出会话编号（`rollout-<时间>-<编号>.jsonl` 末尾那段），加进记录：

```toml
[[record]]
sessions = ["<Claude Code 会话编号>", "<Codex 会话编号>"]
```

阿宁在 Codex 里第一次提问，Symphron 就送来同一份投影。Codex 在改动里发现一个辅助函数会把 `legacy_ref` 字段从列表响应里去掉。C-1 就在它的依据里，于是 Codex 指出这一条，建议保留这个字段，没有放行这处改动。

## 这个案例说明了什么，没说明什么

- 原话要在阿宁存下的消息里找得到，才算依据；理解要经阿宁认可，才算依据。
- 一经更正，旧理解立即从投影里撤下；新理解要等它自己被认可。
- 压缩和换 Agent 都不改变送出的内容，因为两边读的是同一份记录。
- 这里没有演示：批准难以撤回的操作、Hermes、长记录按预算删减。
