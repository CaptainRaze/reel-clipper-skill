# Contributing to `reel-clipper-skill`

Thanks for helping improve **Reel Clipper AI Skill**! Contributions of all sizes are welcome — new caption styles, language rules, bug fixes, reframing improvements, and documentation updates.

## Quick Setup

```bash
git clone https://github.com/CaptainRaze/reel-clipper-skill.git
cd reel-clipper-skill
python3 -m pip install -r requirements.txt
python3 skills/reel-clipper/scripts/check_env.py
```

## Ways to Contribute

- **Caption Styles & Languages**: Add or refine presets and language guidance in `skills/reel-clipper/references/caption-styles-and-languages.md` and `skills/reel-clipper/scripts/generate_ass.py`.
- **Safe-Zone & Rendering Fixes**: Keep edits aligned with the pixel layout documented in `skills/reel-clipper/references/safe-zone-blueprint.md`.
- **Hook & Scoring Improvements**: Propose clearer heuristics in `skills/reel-clipper/references/hook-and-viral-scoring.md`.
- **Bug Reports**: Include your OS, FFmpeg/Python versions, command used, and error output.

## Before Opening a Pull Request

1. Fork the repository and create a feature branch from `main`.
2. Make focused, well-scoped changes.
3. Run the same checks CI runs:
   ```bash
   python3 -m compileall -q skills/reel-clipper/scripts
   bash -n install.sh
   python3 -m json.tool plugin.json > /dev/null
   python3 -m json.tool examples/sample_clip_plan.json > /dev/null
   ```
4. Open a Pull Request describing what changed and why.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
