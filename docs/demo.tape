# Record a terminal demo GIF with vhs (https://github.com/charmbracelet/vhs):
#   pip install -e . && vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 760
Set Theme "GitHub Dark"
Set TypingSpeed 40ms

Type "rice-calibrate --demo | head -32"
Enter
Sleep 4s
Type "rice-calibrate examples/estimates.csv examples/outcomes.csv --out-dir calibration -q --max-brier 0.3; echo exit=$?"
Enter
Sleep 3s
Type "ls calibration"
Enter
Sleep 3s
