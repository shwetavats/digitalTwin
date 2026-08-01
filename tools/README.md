# Deliverable builder

`build_deliverables.py` regenerates the editable synopsis and presentation from the supplied college PowerPoint template.

```bash
python3 -m venv .venv-docs
.venv-docs/bin/python -m pip install -r tools/requirements.txt
ONCOTWIN_PPT_TEMPLATE="/path/to/PPT Format of Project 2026-27.pptx" \
  .venv-docs/bin/python tools/build_deliverables.py
```

Outputs are written to `final_deliverables/`. PDF export is kept separate because it depends on the office software installed on the host computer.
