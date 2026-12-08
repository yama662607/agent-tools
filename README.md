# agent-tools

[English](README.en.md)

yama662607 が公開しているコーディングエージェント用スキルの索引です。スキルはそれぞれ独立したリポジトリで、バージョン・変更履歴・Issue を個別に管理しています。

| スキル | 内容 | リリース |
|---|---|---|
| [paper-research](https://github.com/yama662607/paper-research) | 論文の探索・DOI 検証・選別と、京大 EZproxy 経由での Zotero 保存 | [Releases](https://github.com/yama662607/paper-research/releases) |
| [slide-creator](https://github.com/yama662607/slide-creator) | PowerPoint（.pptx）の作成・編集・検査。ストーリーボード、数式、動画、学術ポスター | [Releases](https://github.com/yama662607/slide-creator/releases) |
| [molecular-blender](https://github.com/yama662607/molecular-blender) | 微小管・キネシン滑走系や DNA の縮尺付き研究図、Blender 部品、滑走動画 | [Releases](https://github.com/yama662607/molecular-blender/releases) |

どのリポジトリも Claude Code / Codex / Antigravity / Grok のプラグインとしても入ります。

## 入れ方

スキルごとに入れます。各リポジトリの README に詳しい手順があります。

```bash
# skills CLI（Claude Code / Codex / Antigravity などに一度に入る）
npx skills add yama662607/<スキル名> -g -a claude-code -a codex -a antigravity
```

Claude Code では、このリポジトリをマーケットプレイスとして登録すると、上のスキルをまとめて選べます。

```
/plugin marketplace add yama662607/agent-tools
/plugin install paper-research@agent-tools
```

Codex でも同じように使えます。

```bash
codex plugin marketplace add https://github.com/yama662607/agent-tools
codex plugin add paper-research@agent-tools
```

## 以前の構成から移った方へ

2026-12-08 まで、このリポジトリに全スキルを置いていました。

- 論文調査の4スキル（`paper-research-workflow`、`paper-download-kyoto-u`、`ncbi-pmc-skill`、`web-search-antigravity`）は、一つのスキル [paper-research](https://github.com/yama662607/paper-research) にまとめました。古いスキルを入れている場合は削除してから入れ直してください。
- `slide-creator` のインストールガイドは [slide-creator/install](https://github.com/yama662607/slide-creator/tree/main/install) に移りました。
- 以前のタグ（`v0.1.0`〜`v0.4.0`）はこのリポジトリに残っているので、固定したタグを参照するガイドはそのまま読めます。
