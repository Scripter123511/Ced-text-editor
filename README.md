# ced

Terminal code-editor voor Termux gebouwd met Python en Textual.

## Functies
- Auto-indent (4 spaties) na Python blok-keywords (`if`, `else`, `for`, `def`, enz.)
- Optiemenu (`Ctrl+O`) met schakelaars voor `Improve " and (` en `Auto indent`
- Shortcut-overzicht (`Ctrl+F`)
- Direct opslaan (`Ctrl+S`) en uitvoeren met Python (`Ctrl+R`)
- Ingebouwde Python regex syntax-highlighting

## Installatie & Gebruik
```bash
chmod +x code_editor_ui.py
cat <<'BIN' > "\$PREFIX/bin/ced"
#!/data/data/com.termux/files/usr/bin/bash
if [ \$# -lt 1 ]; then
    echo "Gebruik: ced <bestand>"
    exit 1
fi
CED_LAUNCHER=1 exec "\$HOME/ced/code_editor_ui.py" "\$1"
BIN
chmod +x "\$PREFIX/bin/ced"

ced <bestand>
```
