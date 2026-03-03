import PyInstaller.__main__
import os
import shutil
import time
import sys
import tempfile

def remove_with_retry(path, retries=5, delay=2):
    for i in range(retries):
        try:
            if os.path.exists(path):
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path)
            return True
        except PermissionError:
            print(f"アクセス拒否: {path}。リトライ {i+1}/{retries}...")
            time.sleep(delay)
    return False

# ビルド設定
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--light', action='store_true', help='Exclude Moonshine (transformers/torch) for a smaller build')
args, unknown = parser.parse_known_args()

is_light = args.light
app_name = "AI一括文字起こし" + ("_Light" if is_light else "")
base_dir = os.path.abspath(os.path.dirname(__file__))

# ... (中略: temp_build_root 等の定義はそのまま) ...
# (ビルドパス設定)
temp_build_root = os.path.join(tempfile.gettempdir(), f"pyinstaller_build_{int(time.time())}")
os.makedirs(temp_build_root, exist_ok=True)
temp_dist = os.path.join(temp_build_root, "dist")
temp_work = os.path.join(temp_build_root, "build")
final_dist_dir = os.path.join(base_dir, "dist")

options = [
    os.path.join(base_dir, 'main.py'),
    f'--name={app_name}',
    '--windowed',
    '--noconfirm',
    '--clean',
    f'--icon={os.path.join(base_dir, "app_icon.ico")}',
    '--onedir',
    f'--distpath={temp_dist}',
    f'--workpath={temp_work}',
    f'--specpath={temp_build_root}',

    '--collect-all=tkinterdnd2',
    '--collect-all=faster_whisper',
    '--collect-all=ctranslate2',
    '--collect-all=soundfile',
]

if is_light:
    print(">>> Light版ビルドを実行します (transformers/torchを除外)")
    options += [
        '--exclude-module=transformers',
        '--exclude-module=torch',
        '--exclude-module=huggingface_hub',
        '--exclude-module=tokenizers',
    ]
else:
    print(">>> Full版ビルドを実行します (Moonshine対応)")
    options += [
        '--collect-all=transformers',
        '--collect-all=torch',
        '--collect-all=tokenizers',
        '--collect-all=huggingface_hub',
        '--hidden-import=transformers.models.moonshine',
        '--hidden-import=transformers.models.moonshine.modeling_moonshine',
        '--hidden-import=transformers.models.moonshine.configuration_moonshine',
        '--exclude-module=torch.cuda',
        '--exclude-module=torch.distributed',
        '--exclude-module=caffe2',
        '--exclude-module=torchvision',
        '--exclude-module=torchaudio',
    ]

# ffmpegを内部に同梱
options += [f'--add-data={os.path.join(base_dir, "ffmpeg")};ffmpeg']

print(f"ビルド開始 (Tempディレクトリ使用): {temp_build_root}")
print("※ 日本語パス問題を回避するため一時フォルダでビルドします。")

try:
    PyInstaller.__main__.run(options)
    
    # 成功したら元の場所に移動
    print("ビルド成功。成果物を移動中...")
    
    # 既存の出力先を削除
    remove_with_retry(final_dist_dir)
    os.makedirs(final_dist_dir, exist_ok=True)
    
    # Tempから移動
    src_app_folder = os.path.join(temp_dist, app_name)
    dst_app_folder = os.path.join(final_dist_dir, app_name)
    
    if os.path.exists(src_app_folder):
        shutil.move(src_app_folder, dst_app_folder)
        print(f"完了: {dst_app_folder}")
        
        # EXEの最終確認
        final_exe = os.path.join(dst_app_folder, f"{app_name}.exe")
        if os.path.exists(final_exe):
            print(f"実行ファイルの準備が整いました: {final_exe}")
        else:
            print("エラー: 実行ファイルが見つかりません。")
    else:
        print(f"エラー: src_app_folder が見つかりません: {src_app_folder}")

except Exception as e:
    print(f"ビルド失敗: {e}")
    sys.exit(1)
finally:
    # 一時フォルダのクリーンアップはユーザーが後で（または自動で）行うよう、
    # ここではあえて残しておくか、慎重に削除する
    # remove_with_retry(temp_build_root)
    pass