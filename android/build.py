"""Builds Beaver.apk without Gradle: aapt2 + javac + d8 + zipalign + apksigner.
Usage: python build.py <hero.jpg>   (hero image is used for the launcher icon)"""
import os, re, shutil, subprocess, sys, zipfile, secrets
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

ROOT = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(ROOT, '..', 'game')
SDK = os.path.join(os.environ['LOCALAPPDATA'], 'Android', 'Sdk')
BT = os.path.join(SDK, 'build-tools', '35.0.0')
JAR = os.path.join(SDK, 'platforms', 'android-35', 'android.jar')
JDK = r'C:\Program Files\Android\Android Studio1\jbr\bin'
B = os.path.join(ROOT, 'build')

def run(*a):
    print('>', ' '.join(os.path.basename(str(x)) if i == 0 else str(x) for i, x in enumerate(a))[:200])
    env=dict(os.environ);env['JAVA_HOME']=os.path.dirname(JDK);env['PATH']=JDK+os.pathsep+env['PATH']
    subprocess.run([str(x) for x in a], check=True, env=env)

# ---------- 1. web assets (offline: local three.js + fonts)
www = os.path.join(ROOT, 'assets', 'www')
html = open(os.path.join(GAME, 'index.html'), encoding='utf-8').read()
html = html.replace('https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js', 'lib/three.min.js')
html = re.sub(r'https://cdn\.jsdelivr\.net/npm/three@0\.128\.0/examples/js/(?:shaders|postprocessing)/', 'lib/', html)
html = html.replace('<link rel="preconnect" href="https://fonts.googleapis.com">', '')
html = re.sub(r'<link href="https://fonts\.googleapis\.com/[^"]*" rel="stylesheet">', '<link href="fonts/rubik.css" rel="stylesheet">', html)
assert 'https://' not in re.sub(r'<!--.*?-->', '', html, flags=re.S).replace('https://"+', ''), 'external URL left in html'
open(os.path.join(www, 'index.html'), 'w', encoding='utf-8').write(html)
shutil.copytree(os.path.join(GAME, 'tex'), os.path.join(www, 'tex'), dirs_exist_ok=True)

# ---------- 2. resources: strings, theme, adaptive icon
res = os.path.join(ROOT, 'res')
def w(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8').write(s)
w(os.path.join(res, 'values', 'strings.xml'), '<?xml version="1.0" encoding="utf-8"?>\n<resources><string name="app_name">Бобёр</string></resources>\n')
w(os.path.join(res, 'values', 'colors.xml'), '<?xml version="1.0" encoding="utf-8"?>\n<resources><color name="bg">#0C1810</color><color name="icon_bg">#2C4A26</color></resources>\n')
w(os.path.join(res, 'values', 'styles.xml'), '<?xml version="1.0" encoding="utf-8"?>\n<resources><style name="GameTheme" parent="@android:style/Theme.Material.NoActionBar.Fullscreen"><item name="android:windowBackground">@color/bg</item><item name="android:statusBarColor">@color/bg</item><item name="android:navigationBarColor">@color/bg</item></style></resources>\n')
w(os.path.join(res, 'values-v31', 'styles.xml'), '<?xml version="1.0" encoding="utf-8"?>\n<resources><style name="GameTheme" parent="@android:style/Theme.Material.NoActionBar.Fullscreen"><item name="android:windowBackground">@color/bg</item><item name="android:windowSplashScreenBackground">@color/bg</item><item name="android:windowSplashScreenAnimatedIcon">@mipmap/ic_launcher_foreground</item></style></resources>\n')
ad = '<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android"><background android:drawable="@color/icon_bg"/><foreground android:drawable="@mipmap/ic_launcher_foreground"/></adaptive-icon>\n'
w(os.path.join(res, 'mipmap-anydpi-v26', 'ic_launcher.xml'), ad)
w(os.path.join(res, 'mipmap-anydpi-v26', 'ic_launcher_round.xml'), ad)

hero = Image.open(sys.argv[1]).convert('RGB')
# square crop around the beaver (hero shot is 800x600, beaver head left of centre)
crop = hero.crop((150, 120, 590, 560))
crop = ImageEnhance.Contrast(ImageEnhance.Color(crop).enhance(1.15)).enhance(1.06)
DENS = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
for d, k in DENS.items():
    fol = os.path.join(res, 'mipmap-' + d); os.makedirs(fol, exist_ok=True)
    fg = crop.resize((int(108 * k), int(108 * k)), Image.LANCZOS)  # adaptive foreground, full bleed
    fg.save(os.path.join(fol, 'ic_launcher_foreground.png'))
    n = int(48 * k); big = crop.resize((n * 4, n * 4), Image.LANCZOS)
    for name, rad in (('ic_launcher', int(n * 4 * .22)), ('ic_launcher_round', n * 2)):
        m = Image.new('L', big.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, big.size[0] - 1, big.size[1] - 1), rad, fill=255)
        ic = Image.new('RGBA', big.size, (0, 0, 0, 0)); ic.paste(big, (0, 0), m)
        ic.resize((n, n), Image.LANCZOS).save(os.path.join(fol, name + '.png'))
# store icon for the website
Image.open(os.path.join(res, 'mipmap-xxxhdpi', 'ic_launcher.png')).save(os.path.join(ROOT, 'icon-192.png'))

# ---------- 3. compile + link
shutil.rmtree(B, ignore_errors=True); os.makedirs(os.path.join(B, 'classes'))
run(os.path.join(BT, 'aapt2.exe'), 'compile', '--dir', res, '-o', os.path.join(B, 'res.zip'))
run(os.path.join(BT, 'aapt2.exe'), 'link', '-o', os.path.join(B, 'base.apk'), '-I', JAR, '--manifest', os.path.join(ROOT, 'AndroidManifest.xml'),
    '-A', os.path.join(ROOT, 'assets'), '--auto-add-overlay', '-0', 'jpg', '-0', 'woff2', os.path.join(B, 'res.zip'))
src = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(ROOT, 'src')) for f in fs if f.endswith('.java')]
run(os.path.join(JDK, 'javac.exe'), '-encoding', 'UTF-8', '--release', '11', '-classpath', JAR, '-d', os.path.join(B, 'classes'), *src)
cls = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(B, 'classes')) for f in fs if f.endswith('.class')]
run(os.path.join(BT, 'd8.bat'), '--release', '--min-api', '24', '--lib', JAR, '--output', B, *cls)
with zipfile.ZipFile(os.path.join(B, 'base.apk')) as zi, zipfile.ZipFile(os.path.join(B, 'unsigned.apk'), 'w') as zo:
    for info in zi.infolist():
        ni = zipfile.ZipInfo(info.filename, date_time=(2026, 1, 1, 0, 0, 0)); ni.compress_type = info.compress_type
        zo.writestr(ni, zi.read(info.filename))
    ni = zipfile.ZipInfo('classes.dex', date_time=(2026, 1, 1, 0, 0, 0)); ni.compress_type = zipfile.ZIP_DEFLATED
    zo.writestr(ni, open(os.path.join(B, 'classes.dex'), 'rb').read())
run(os.path.join(BT, 'zipalign.exe'), '-p', '-f', '4', os.path.join(B, 'unsigned.apk'), os.path.join(B, 'aligned.apk'))

# ---------- 4. sign (keystore created once, password kept next to it, never printed)
ks = os.path.join(ROOT, 'beaver-release.jks'); pw_file = os.path.join(ROOT, 'beaver-release.password.txt')
if not os.path.exists(ks):
    pw = secrets.token_urlsafe(18); open(pw_file, 'w').write(pw)
    run(os.path.join(JDK, 'keytool.exe'), '-genkeypair', '-keystore', ks, '-alias', 'beaver', '-keyalg', 'RSA', '-keysize', '3072', '-validity', '10000',
        '-storepass:file', pw_file, '-keypass:file', pw_file, '-dname', 'CN=Beaver Forest Game, O=Beaver Game')
out = os.path.join(ROOT, 'Beaver.apk')
run(os.path.join(BT, 'apksigner.bat'), 'sign', '--ks', ks, '--ks-key-alias', 'beaver', '--ks-pass', 'file:' + pw_file,
    '--out', out, os.path.join(B, 'aligned.apk'))
run(os.path.join(BT, 'apksigner.bat'), 'verify', '--print-certs', out)
print('APK:', out, os.path.getsize(out) // 1024, 'KB')
