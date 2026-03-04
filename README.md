# AI一括文字起こし (AI Batch Transcriber)

複数のAIエンジンを選択し、複数の動画・音声ファイルを一括で文字起こしできるデスクトップツールです。

## 特徴

- **マルチエンジン対応**: 高精度な `faster-whisper` と、軽量な `Moonshine` を選択可能。
- **一括処理**: 複数のファイルをドラッグ＆ドロップで追加し、連続で自動処理します。
- **マルチプラットフォーム**: Windows, Mac, Linux で動作・ビルドが可能。
- **かんたんビルド**: Windows向けには、ワンクリックでEXE化・ZIP化できるバッチファイルを用意しています。

---

## 開発・ビルドの準備（初回のみ）

リポジトリをクローンした後、**バッチファイルから実行・ビルドする場合でも、以下の事前準備が必要**です。

1. **仮想環境の作成**
   ※Python3.9以上がインストールされ、環境変数の設定がしてあることが前提です。
   プロジェクトのルート（このREADMEがある場所）でターミナルを開き、以下を実行してください。

   ```bash
   python -m venv .venv
   ```

   ※ `create_package.bat` は、この `.venv` フォルダ内のPythonを使用してビルドを行います。

---

## 使い方

### 1. アプリを起動する

ターミナルから直接起動する場合：

```bash
.\.venv\Scripts\python main.py
```

### 2. 配布用パッケージ（EXE）を作成する

Windowsユーザー向けに、ビルドとパッケージングを自動で行うバッチファイルを用意しています。

- **日本語環境**: `create_package_ja.bat` を実行（Shift-JIS版）
- **English**: Run `create_package_en.bat` (UTF-8 version)

1. バッチファイルをダブルクリックで実行
   - **目安時間**: 5分〜15分程度（PC性能・ネットワーク速度による）
2. 画面の指示に従い、以下を選択してください。
   - **Light版**: Whisperのみ（約500MB / 推奨）
   - **Full版**: Moonshine同梱（数GB / 巨大）
3. 完了すると、フォルダ直下に配布用の **`Portable.zip`** が生成されます。

---

## 主要ファイル・フォルダの構成

| ファイル/フォルダ | 役割 |
| :--- | :--- |
| **`main.py`** | アプリ本体のソースコード。 |
| **`create_package_ja.bat`** | 【重要】ビルド・ZIPパッケージ化を自動で行うバッチ（日本語版）。 |
| **`create_package_en.bat`** | 【English】Build and Package automation script (English version). |
| **`build.py`** | PyInstallerによるビルドロジック（バッチから呼び出されます）。 |
| **`AI_model_memo.md`** | 各AIエンジンやモデルの詳細な比較ガイド。 |
| **`app_icon.ico`** | アプリケーションのアイコンファイル。 |
| **`requirements.txt`** | 必要なPythonライブラリの一覧。 |
| **`.github/`** | GitHub Actionsによる自動ビルド設定。 |

---

## 環境要件

- **OS**: Windows 10/11, macOS, Linux
- **Python**: 3.9 以上
- **FFmpeg**: 必須（`download_ffmpeg.py` で自動取得、またはパスが通っていること）

## ライセンス

このプロジェクト自体は **MIT License** の下で公開されています。詳細は [LICENSE](LICENSE) ファイルをご確認ください。

### サードパーティ・ライセンスについて
使用している音声認識エンジンやライブラリのライセンス詳細は [LICENSES_THIRD_PARTY.md](LICENSES_THIRD_PARTY.md) をご覧ください。

**重要事項:**
- **faster-whisper**: MIT（商用利用制限なし）
- **Moonshine (日本語/韓国語)**: **Moonshine AI Community License**
  - **年商 100万ドル (約1.5億円) 未満** の組織・個人に限り、商用利用を含め無料で使用可能です。
  - 詳細は [LICENSES_THIRD_PARTY.md](LICENSES_THIRD_PARTY.md) 内の Moonshine 項をご確認ください。
