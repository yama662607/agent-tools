# agent-tools

[日本語](README.md)

An index of the coding-agent skills published by yama662607. Each skill lives in its own repository with its own versions, changelog, and issues.

| Skill | What it does | Releases |
|---|---|---|
| [paper-research](https://github.com/yama662607/paper-research) | Find, verify, and screen papers, and save them to Zotero through Kyoto University's EZproxy | [Releases](https://github.com/yama662607/paper-research/releases) |
| [slide-creator](https://github.com/yama662607/slide-creator) | Create, edit, and inspect PowerPoint (.pptx) decks: storyboards, equations, video, academic posters | [Releases](https://github.com/yama662607/slide-creator/releases) |
| [molecular-blender](https://github.com/yama662607/molecular-blender) | Scaled research figures, Blender assets, and gliding animations of microtubule–kinesin systems and DNA | [Releases](https://github.com/yama662607/molecular-blender/releases) |

Every repository also installs as a Claude Code, Codex, Antigravity, or Grok plugin.

## Install

Install each skill separately; each repository's README has the details.

```bash
# skills CLI (installs into several agents at once)
npx skills add yama662607/<skill> -g -a claude-code -a codex -a antigravity
```

In Claude Code, add this repository as a marketplace to choose from all of the skills above:

```
/plugin marketplace add yama662607/agent-tools
/plugin install paper-research@agent-tools
```

Codex works the same way:

```bash
codex plugin marketplace add https://github.com/yama662607/agent-tools
codex plugin add paper-research@agent-tools
```

## Moving from the old layout

Until 2026-12-08 this repository held all of the skills.

- The four paper skills (`paper-research-workflow`, `paper-download-kyoto-u`, `ncbi-pmc-skill`, `web-search-antigravity`) were merged into one skill, [paper-research](https://github.com/yama662607/paper-research). Remove the old skills before installing it.
- The `slide-creator` install guides moved to [slide-creator/install](https://github.com/yama662607/slide-creator/tree/main/install).
- The old tags (`v0.1.0`–`v0.4.0`) stay in this repository, so guides pinned to a tag still resolve.
