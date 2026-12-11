"""
fix_repo.py - makes the 2018 repo run on modern Python, NumPy 2 and scikit-learn 1.x.
Run it once from inside the wsn_localization_tracking folder:   python fix_repo.py
It only fixes compatibility problems. It does NOT change what the code computes.
"""
import os

def patch(path, replacements):
    if not os.path.exists(path):
        return
    text = open(path).read()
    count = 0
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new)
            count += 1
    open(path, "w").write(text)
    print(f"  {path}: {count} fix(es)")

# Fix 1: joblib used to live inside scikit-learn; now it is a separate package.
JOBLIB = ("from sklearn.externals import joblib", "import joblib")

# Fix 2: np.linspace needs a whole number of points; np.sqrt(16) gives 4.0, not 4.
# Fix 3: np.random.normal(..., 1) returns a list holding one number; we need the number itself.
# Fix 4: the error metric no longer accepts the old 'np.matrix' type, so we convert first.
METRIC = ("np.random.seed(76)\n",
          "np.random.seed(76)\n"
          "_sk_mae = mean_absolute_error\n"
          "def mean_absolute_error(a, b):\n"
          "\treturn _sk_mae(np.asarray(a), np.asarray(b))\n")

print("Applying fixes...")
patch(" main.py", [JOBLIB, METRIC])
for f in ["Lib/Kalman3.py", "Random Fourier Features/Lib/Kalman3.py", "model/Model.py"]:
    patch(f, [JOBLIB])
for f in ["Lib/rssi_gen.py", "model/Lib/rssi_gen.py", "Random Fourier Features/Lib/rssi_gen.py"]:
    patch(f, [("np.sqrt(16))", "int(np.sqrt(16)))"),
              ("np.random.normal(0,abs(0.05*rssi),1)", "np.random.normal(0,abs(0.05*rssi))")])
patch("WSN/WSN.py", [("np.sqrt(anchor_points))", "int(np.sqrt(anchor_points)))"),
                     ("np.sqrt(offline_points) )", "int(np.sqrt(offline_points)) )"),
                     ("np.random.normal(0 , abs(0.05*RSSI[i,j]) , 1 )",
                      "np.random.normal(0 , abs(0.05*RSSI[i,j]))")])
print('Done. Now run:   python " main.py"')
