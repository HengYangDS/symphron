---
subject: docs:zh:guide
role: how-to
state: canonical
relations:
  part_of: docs:zh
---

# 让你的要求在各家编程 Agent 里一直作数

Symphron 把你对编程 Agent 说过的要求一直摆在它们面前：会话再长、上下文被压缩之后、换了一家 Agent，都一样。它原样保存你的话，让 Agent 写下自己怎么理解，并记下你是否认可这个理解。支持 Claude Code、Codex 和 Hermes。

## 问题在哪

用 Agent 干活时，要求会在三个地方丢掉：

- **压缩。** 会话的上下文满了，Agent 会把较早的对话换成一段摘要。早先顺口交代的一句，摘要里留下了才算数。
- **换 Agent。** 新开的会话或另一家 Agent，只从自己的说明文件起步，你上一个会话里说的话不在里面。
- **理解没人核对。** 「别把接口改坏了」这样的短句需要解释。Agent 自己形成一种理解就照着做了，没人拿这个理解来问你。

真正有用的证据在你自己的会话里：同一句话你重复了几次，Agent 照着你不会同意的理解做了几次。[怎么量效果](#怎么量效果)一节说明怎么数。

## 用之前与用之后

|                        | 不用 Symphron                | 用 Symphron                                                                     |
| ---------------------- | ---------------------------- | ------------------------------------------------------------------------------- |
| 长会话早期说过的要求   | 摘要留下了才保得住           | 每次提问都原样送到，压缩或恢复会话后再送一次                                    |
| 换一家 Agent           | 只从它自己的说明文件起步     | 在工作目录相同的会话里，收到的内容相同                                          |
| Agent 对一句短话的理解 | 自己理解、自己照做，没人知道 | 写进记录，你认可之前一直列在「待认可」下                                        |
| 你更正过的理解         | 旧理解还留在对话历史里       | 被更正的那一版立即撤下，Agent 写出新理解之前只显示你的原话                      |
| 你的原话               | 在摘要里被转述               | 原样保存一次，存进只追加的账本；gitleaks 认出的密钥、口令一类敏感内容先遮掉再存 |

## 怎么装

需要 [uv](https://docs.astral.sh/uv/)、[gitleaks](https://github.com/gitleaks/gitleaks)（没有它 Symphron 什么也不存；最低版本见 [`conventions.toml`](../../src/symphron/conventions.toml) 的 `[redaction]`），以及 Claude Code、Codex、Hermes 中至少一家。Symphron 支持 macOS（Apple 芯片）和 Linux（x64、arm64）；其他平台（包括 Windows）不支持。

1. 从某个发布标签安装命令。有哪些标签、各版本带了什么，见 [`CHANGELOG.md`](../../CHANGELOG.md)。
   ```bash
   uv tool install "git+https://github.com/HengYangDS/symphron@<标签>"
   ```

   uv 会按项目的 `requires-python` 选合适的 Python。装好后运行 `symphron --version`，它打印的版本号就是你装的那个标签去掉开头的 `v`。

2. 先看会写什么，再写。
   ```bash
   symphron install                              # 列出计划：每家要动的文件和条目，什么也不写
   symphron install --apply --reply-form <文件>  # 写入钩子条目，并把你的回复格式作为一个带标记的区块写入
   symphron install --check                      # 报告现状，什么也不改
   ```

   `--reply-form` 可以不带。那个文件始终是你的，Symphron 不留副本；区块落在哪里，计划里会列出。Symphron 不为 Claude Code 写区块：它的落点是你自己的输出风格（output style），`--check` 只报告、不写入。请把回复格式和[下面的约定](#平时怎么用)放进你的输出风格，或者放进你的 `CLAUDE.md`。

3. `--check` 会为每家列出还要做的步骤，照着做。新的或改过的钩子，Codex 要你在 Codex 里信任之后才运行，Hermes 要你批准之后才运行（设为自动接受钩子的除外）。这两件事 Symphron 都不替你做。

## 写你的记录

一份记录由两部分组成：你自己的一个 Markdown 文件（正文），加几行配置。正文里一条要求占一项：

```markdown
### C-1 · constraint · active

- Words: 「2.0 之前别把公开接口改坏了。」
- Reading (inference, likely): 2.0 发布之前，响应里的字段不删、不改名、不改类型；可以加新字段。
- Relations: limits T-1.
```

- 标题写成 `### <编号> · <层级> · <状态>`。语法接受哪些层级和状态、哪些状态会被送出，见 `conventions.toml` 的 `[body]`。`Words`、`Reading` 这些字段名，`constraint`、`active` 这些层级名和状态名，都照原样用英文。
- `Words` 放你的原话，每段用「」括起。只有在 Symphron 存下的你的消息里逐字找得到，这段才算你的原话；找不到就标为未核实。
- `Reading` 是 Agent 的理解，要标明是推断。`Relations` 可以写 `serves G-1` 或 `limited by C-1`。

用 `symphron record init` 登记这份记录。它写配置、建账本目录，并打印登记出来的东西；你的正文只被读取，不会被搬走、复制或改写：

```bash
symphron record init --body /absolute/path/to/record.md --scope /absolute/path/to/work --until 2031-06-30
```

一份记录在它 `scope` 列出的目录里生效，会话的工作目录落在其中就算被服务。`--scope` 可以给多次。两份记录的目录不许重叠：`record init` 碰到一个包含它、或落在它里面的别的记录的目录，会拒绝并点名两份记录。`--name` 不给时用正文的文件名。

会话编号是收窄，不是划定范围。`record status` 和 `install --check` 会列出每份记录的目录和它收窄到哪些会话；只写了会话、没写目录的记录只为那些会话服务，这跟目录出现之前写下的配置行为一样。查会话编号：Claude Code 是 `~/.claude/projects/<项目目录>/` 下对话记录的文件名（去掉 `.jsonl`）；Codex 是 `~/.codex/sessions/<年>/<月>/<日>/` 下 `rollout-<时间>-<编号>.jsonl` 里末尾那段编号；Hermes 用 `hermes sessions list` 查。

`record init` 也能登记会话：`--session ID` 和 `--conversation ID` 都可以给多次，写明这份记录为哪些会话服务；一份记录至少要有目录、会话或对话三者之一。Claude Code 桌面应用在某些中断之后，会用新的会话编号接着同一个对话，并通过 `CLAUDE_CODE_HOST_SESSION_ID` 把对话本身的编号告诉钩子；把这个编号用 `--conversation` 登记进去，对话换了会话编号也照样被服务。对话里的 Agent 用 `echo $CLAUDE_CODE_HOST_SESSION_ID` 就能打印出来。这个对话用过的会话编号也要用 `--session` 一并列上，那些会话里你说过的话才会存进账本。某个会话或对话已经由另一份生效中的记录服务时，`record init` 会拒绝。`--budget CHARS` 设投影的字数上限。

`symphron record status` 报告每份记录：正文、正文现在的哈希与登记时的哈希、各项按状态的计数、最近一次账本更新和最近一次送达的时刻（按本机时间写，带 UTC 偏移），以及它还在生效还是已经到期。正文在产品之外被改过，两个哈希就不一样。`body defects` 数出生效中却在层级要求的字段上没有值、或者 Plan 指的文件没写到这个条目的项，每条各占一行；`none` 表示这份记录没有这类缺口。`install --check` 报告同一份状态，并在每个生命周期事件上点名别的工具留下的条目，让第二个投影者看得见，而不去改动它。

Hermes 的钩子在它的网关进程里运行，所以要设 `SYMPHRON_HOME`，就得在网关启动的环境里设；`--check` 会打印它自己读的是哪个目录，那不一定是网关读的目录。

账本（存下的原话、Claude Code 里 Agent 问过你的问题、每条理解的各个版本、送达日志）放在配置文件所在目录的 `records/<name>/` 下；这个目录默认是 `~/.config/symphron/`，设了 `SYMPHRON_HOME` 时以它指的目录为准。

## 平时怎么用

每次提问时，以及压缩或恢复会话之后，Agent 都会收到一份投影，也就是从记录生成、每次送给它的那份内容：核实过的原话和你认可的理解列在「依据」（Agent 看到的标签是 Basis）下，其余的连同状态列在「待认可」（To confirm）下。每轮结束时，Symphron 把你新说的话存进账本；在 Claude Code 里，还会把 Agent 问过你的问题存进问题日志。Codex 和 Hermes 的会话记录没有可供提取的问题日志，那里只存原话。它从上一轮停下的地方接着读每个会话的记录，所以一轮结束时的开销只跟新增的内容有关；读完本会话，再读这份记录列出的其他会话。一份会话记录太大、一轮的时限内读不完，就分几轮读完；读完之前，投影的第一行会说还有多少字节没读，并点名记录列出、却找不到会话记录的会话。

把下面这段约定交给你的 Agent，放进回复格式或说明文件都行：

```text
复述你对我记录里某一项的理解时，一条消息只复述一项，写成：
我这样理解：[<编号> v<N>] <理解，与记录正文里写的一字不差>
<N> 是这项理解在记录账本目录 readings.jsonl 里的最新版本号。
我认可一条理解，不等于批准任何操作。
```

认可只在 Claude Code 里生效：它的会话记录里有 Agent 展示的问题和复述；在 Codex 和 Hermes 里，你的回答会存成原话，但认可不了任何理解：没在 Claude Code 里认可过的理解停在「未反驳」，在 Claude Code 里认可过的仍是已认可。在 Claude Code 里，认可一条理解有两种办法：在 Agent 的提问控件里选认可的选项；或者在它只复述了一项之后，你发的下一条消息以一句认可开头（比如「认可」「同意」，后面紧跟标点、空格或什么也不跟）。在控件里答别的内容，就是更正这条理解（选不认可则作废，选跳过则不变）；Agent 随后改写，新的一版再走一遍同样的流程。哪些说法算数，见 `conventions.toml` 的 `[agreement]`。

复述过很久、一直没回答的理解，显示为「未反驳」，不会显示为认可。认可了一条理解，并不批准它所允许的、难以撤回的操作；要批准这样的操作，Agent 得另外问你一次。

有三样做法让记录用得上，一并写进上面那段约定：

- 一项只放一条要求，写成 Agent 能照着做的一条规则：`Words` 放你的原话，一字不改；`Reading` 放 Agent 的理解。两条要求混在一项里就拆开，这样每一条能单独认可、限定或撤回。
- 只要理解的不同读法会改变 Agent 的做法，它就要复述：动这项要求之前、这项要求改过之后、你的话能读出不止一种意思时。一次只复述一项，格式照上面那段。
- 动一项要求允许的操作之前，Agent 要读整项，不能只看投影里的那一行。投影里的一行只是提醒，正文才是那项要求。

## 目的地

你自己打出的每条消息都要在记录正文里有个目的地：正文里的某项编号，或者没有，配一个
`conventions.toml` 里 `[destinations]` 表列出的原因码（`acknowledgement`、`question`、`answer`）。
目的地记在账本旁的 `destinations.jsonl` 里，每条写明消息的编号和原话哈希、目的地、记录人（规则及其
版本，或 Agent 及其会话）和 UTC 时间；同一条消息以最新一条为准，早先的留着。控件回答、转述的话和
来源未定的消息都不需要。

每轮结束时，钩子先存下你的原话，再对每条还没有目的地的自己打出的消息套用确认规则：去掉所有空白并
折叠大小写后，如果文本在 `[destinations]` 的词表里、长度也不超过上限，规则就记下一条目的地为没有、
原因为 `acknowledgement`。钩子第一次还会在账本旁写 `destinations.json`，记下当时已存的原话条数；在
那之前存的消息算作更早的积压。

投影里有一节「No destination yet」，列出标记之后存入、还没有目的地的消息，按列表上限取最新的若干
条，并给出更早的条数；投影到了预算上限时，这一节会缩短或略去。

剩下的消息由 Agent 用下面的命令记下目的地：

```text
symphron destination set --record NAME --message ID (--item ITEM | --none REASON) --agent AGENT --session ID
```

`symphron destination list [--record NAME] [--limit N]` 先套用确认规则，再按从早到晚打印仍没有目的地
的消息；不带 `--record` 时读每份记录。`symphron record status` 会为每份记录报告：有目的地的自己打出
的消息多少条、没有的多少条、由规则决定的多少条。

## 怎么量效果

不用 Symphron 数一周，用了再数一周：

- 你把早先说过的要求又说了几次；
- Agent 照某个理解做了，你事后又更正了它，这样的事有几次。

其余的看 Symphron 自己的记录：账本目录里的 `deliveries.jsonl` 每送达一次记一行，写明大小和删减了什么；投影里的「待认可」列出还在等你回答的理解。这些是你自己使用中的信号，不是对照实验。

## 怎么卸

```bash
symphron install --uninstall  # 只撤掉那次运行写入的内容，并用记下的哈希逐个核对文件
uv tool uninstall symphron
```

你的记录正文、配置和账本都留着。不想要了，自己删掉配置和账本所在的目录，正文文件放在别处的话另删。

## 团队里用

每位成员从同一个发布标签安装，在自己的 Agent 里审阅并信任这些钩子。有管理员的团队还可以统一下发插件和受信任的钩子（Claude 的组织插件市场和托管设置、Codex 的 `requirements.toml`），这条路 Symphron 目前还不提供。一份记录装的是一个人的原话和授权：可以分享的是方法，不是记录。

## 一个完整案例

[`case.md`](case.md) 跟着一条要求从说出口走到被照做，中间经过一次更正、一次压缩和一次换 Agent。
