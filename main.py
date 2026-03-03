import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from tkinterdnd2 import DND_FILES, TkinterDnD
from faster_whisper import WhisperModel
from types import SimpleNamespace
import threading
import os
import sys
import time
import queue
import subprocess
import tempfile

try:
    from transformers import MoonshineForConditionalGeneration, AutoProcessor
    import torch
    MOONSHINE_AVAILABLE = True
except ImportError:
    MOONSHINE_AVAILABLE = False

WHISPER_MODELS = ('tiny', 'base', 'small', 'medium', 'large-v3')
WHISPER_LANGS  = ('ja', 'en', 'zh', 'ko', 'fr', 'de', 'es', 'auto')

# 言語+サイズ → HuggingFace モデルID
MOONSHINE_MODEL_MAP = {
    ('en', 'tiny'): 'UsefulSensors/moonshine-tiny',
    ('en', 'base'): 'UsefulSensors/moonshine-base',
    ('ja', 'tiny'): 'UsefulSensors/moonshine-tiny-ja',
    ('ko', 'tiny'): 'UsefulSensors/moonshine-tiny-ko',
}
MOONSHINE_LANGS        = ('en', 'ja', 'ko')
MOONSHINE_SIZES_ALL    = ('tiny', 'base')  # English のみ base あり
MOONSHINE_SIZES_TINY   = ('tiny',)         # ja / ko は tiny のみ


class WhisperApp(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI一括文字起こし")
        self.geometry("1000x700")

        self.add_ffmpeg_to_path()

        # 変数設定
        self.engine = tk.StringVar(value="faster-whisper")
        self.model_size = tk.StringVar(value="base")
        self.device = tk.StringVar(value="cpu")
        self.language = tk.StringVar(value="ja")
        self.compute_type = tk.StringVar(value="int8")
        self.sound_enabled = tk.BooleanVar(value=True)

        # 出力形式
        self.output_srt = tk.BooleanVar(value=True)
        self.output_txt = tk.BooleanVar(value=True)

        # 実行フラグ
        self.is_running = False
        self.stop_requested = False

        # キュー管理
        self.queue_items = []
        self.file_status = {}

        # GUI更新用キュー
        self.gui_queue = queue.Queue()
        self.check_queue()

        self.setup_ui()

    def check_queue(self):
        """キューを定期的にチェックしてGUIを更新"""
        try:
            while True:
                try:
                    task = self.gui_queue.get_nowait()
                except queue.Empty:
                    break

                action, data = task

                if action == "log":
                    self._log_internal(data)
                elif action == "status":
                    self.status_label.config(text=data)
                elif action == "progress":
                    self.progress_var.set(data)
                elif action == "finish":
                    pass
                elif action == "all_finish":
                    self.is_running = False
                    self.status_label.config(text="全処理完了")
                    self.progress_var.set(0)
                    self._log_internal("=== 全処理完了 ===")
                    self.update_start_button_state()
                    self.attributes('-topmost', True)
                    self.attributes('-topmost', False)
                    self.lift()
                    self.focus_force()
                    if self.sound_enabled.get():
                        self.play_finish_sound()
                    messagebox.showinfo("完了", "すべての処理が完了しました。")
                elif action == "file_done":
                    self.update_tree_item(data, status="完了")
                elif action == "update_tree":
                    if isinstance(data, dict):
                        self.update_tree_item(
                            data.get('path'), data.get('status'),
                            data.get('length'), data.get('time')
                        )

                self.gui_queue.task_done()

        except Exception as e:
            print(f"GUI Update Error: {e}")

        self.after(100, self.check_queue)

    def play_finish_sound(self):
        """OSに合わせて完了音を鳴らす"""
        try:
            if sys.platform == 'win32':
                import winsound
                tada_path = os.path.join(os.environ.get('WINDIR', 'C:\\Windows'), 'Media', 'tada.wav')
                if os.path.exists(tada_path):
                    winsound.PlaySound(tada_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                else:
                    winsound.MessageBeep(winsound.MB_OK)
            elif sys.platform == 'darwin':  # macOS
                subprocess.run(['afplay', '/System/Library/Sounds/Glass.aiff'], check=False)
            else:  # Linux等
                # paplay (PulseAudio) または aplay (ALSA) を試行
                try:
                    subprocess.run(['paplay', '/usr/share/sounds/freedesktop/stereo/complete.oga'], check=False)
                except Exception:
                    print('\a')  # システムベル
        except Exception as e:
            print(f"Sound error: {e}")
            print('\a')

    def add_ffmpeg_to_path(self):
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
        
        # OSに応じた実行ファイル名の設定
        ffmpeg_bin = "ffmpeg.exe" if sys.platform == 'win32' else "ffmpeg"
        ffmpeg_path = os.path.join(base_path, "ffmpeg")
        
        if os.path.exists(ffmpeg_path):
            os.environ["PATH"] += os.pathsep + ffmpeg_path
            print(f"Added ffmpeg to PATH: {ffmpeg_path}")
        else:
            print(f"Warning: ffmpeg folder not found at {ffmpeg_path}")

    def setup_ui(self):
        main_paned = ttk.PanedWindow(self, orient=tk.VERTICAL)
        main_paned.pack(fill=tk.BOTH, expand=True)

        top_frame = ttk.Frame(main_paned)
        main_paned.add(top_frame, weight=0)

        top_paned = ttk.PanedWindow(top_frame, orient=tk.HORIZONTAL)
        top_paned.pack(fill=tk.BOTH, expand=True)

        top_left_frame = ttk.Frame(top_paned, padding="10")
        top_paned.add(top_left_frame, weight=0)

        top_right_frame = ttk.Frame(top_paned, padding="10")
        top_paned.add(top_right_frame, weight=1)

        bottom_frame = ttk.Frame(main_paned, padding="10")
        main_paned.add(bottom_frame, weight=1)

        # --- 上部左側 (設定・操作) ---
        settings_frame = ttk.LabelFrame(top_left_frame, text="設定", padding="5")
        settings_frame.pack(fill=tk.X, pady=5)

        # 出力形式
        format_frame = ttk.Frame(settings_frame)
        format_frame.pack(fill=tk.X, padx=5, pady=2)
        ttk.Label(format_frame, text="出力:").pack(side=tk.LEFT)
        ttk.Checkbutton(format_frame, text="SRT", variable=self.output_srt,
                        command=self.update_start_button_state).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(format_frame, text="TXT", variable=self.output_txt,
                        command=self.update_start_button_state).pack(side=tk.LEFT, padx=5)

        # エンジン選択
        ttk.Label(settings_frame, text="エンジン:").pack(anchor=tk.W, padx=5, pady=2)
        self.engine_combo = ttk.Combobox(settings_frame, textvariable=self.engine,
                                         state="readonly", width=15)
        self.engine_combo['values'] = ('faster-whisper', 'moonshine')
        self.engine_combo.pack(fill=tk.X, padx=5, pady=2)
        self.engine_combo.bind("<<ComboboxSelected>>", self.on_engine_change)

        # モデルサイズ
        ttk.Label(settings_frame, text="モデル:").pack(anchor=tk.W, padx=5, pady=2)
        self.model_combo = ttk.Combobox(settings_frame, textvariable=self.model_size,
                                        state="readonly", width=15)
        self.model_combo['values'] = WHISPER_MODELS
        self.model_combo.pack(fill=tk.X, padx=5, pady=2)

        # 言語
        ttk.Label(settings_frame, text="言語:").pack(anchor=tk.W, padx=5, pady=2)
        self.lang_combo = ttk.Combobox(settings_frame, textvariable=self.language,
                                       state="readonly", width=15)
        self.lang_combo['values'] = WHISPER_LANGS
        self.lang_combo.pack(fill=tk.X, padx=5, pady=2)
        self.lang_combo.bind("<<ComboboxSelected>>", self.on_lang_change)

        # 通知音
        ttk.Checkbutton(settings_frame, text="完了音",
                        variable=self.sound_enabled).pack(anchor=tk.W, padx=5, pady=5)

        # ボタンエリア
        btn_frame = ttk.LabelFrame(top_left_frame, text="操作", padding="5")
        btn_frame.pack(fill=tk.X, pady=10)

        ttk.Button(btn_frame, text="ファイル追加",
                   command=self.add_files_dialog).pack(fill=tk.X, pady=5)
        ttk.Button(btn_frame, text="選択削除",
                   command=self.remove_selected_files).pack(fill=tk.X, pady=5)
        ttk.Separator(btn_frame, orient='horizontal').pack(fill='x', pady=5)

        self.start_btn = ttk.Button(btn_frame, text="処理開始", command=self.start_process)
        self.start_btn.pack(fill=tk.X, pady=5, ipady=5)
        self.stop_btn = ttk.Button(btn_frame, text="処理停止",
                                   command=self.stop_process, state='disabled')
        self.stop_btn.pack(fill=tk.X, pady=5)

        # --- 上部右側 (プログレス・ログ) ---
        progress_frame = ttk.Frame(top_right_frame)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 1行目: "進捗:" + "ステータス文字"
        progress_header = ttk.Frame(progress_frame)
        progress_header.pack(fill=tk.X)
        ttk.Label(progress_header, text="進捗:").pack(side=tk.LEFT)
        self.status_label = ttk.Label(progress_header, text="準備完了")
        self.status_label.pack(side=tk.LEFT, padx=(10, 0))

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame,
                                             variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(2, 0))

        log_frame = ttk.LabelFrame(top_right_frame, text="ログ", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True)
        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, state='disabled')
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # --- 下部 (キューリスト) ---
        queue_label_frame = ttk.LabelFrame(bottom_frame, text="処理キュー", padding="5")
        queue_label_frame.pack(fill=tk.BOTH, expand=True)

        list_scroll_y = ttk.Scrollbar(queue_label_frame)
        list_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        list_scroll_x = ttk.Scrollbar(queue_label_frame, orient=tk.HORIZONTAL)
        list_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)

        columns = ("status", "filename", "length", "time")
        self.queue_tree = ttk.Treeview(queue_label_frame, columns=columns, show="headings",
                                       yscrollcommand=list_scroll_y.set,
                                       xscrollcommand=list_scroll_x.set)
        self.queue_tree.heading("status",   text="状態")
        self.queue_tree.heading("filename", text="ファイル名")
        self.queue_tree.heading("length",   text="動画長さ")
        self.queue_tree.heading("time",     text="処理時間")
        self.queue_tree.column("status",   width=80,  stretch=False)
        self.queue_tree.column("filename", width=400, stretch=True)
        self.queue_tree.column("length",   width=100, stretch=False)
        self.queue_tree.column("time",     width=80,  stretch=False)
        self.queue_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        list_scroll_y.config(command=self.queue_tree.yview)
        list_scroll_x.config(command=self.queue_tree.xview)

        self.queue_tree.drop_target_register(DND_FILES)
        self.queue_tree.dnd_bind('<<Drop>>', self.on_drop)
        queue_label_frame.drop_target_register(DND_FILES)
        queue_label_frame.dnd_bind('<<Drop>>', self.on_drop)
        self.drop_target_register(DND_FILES)
        self.dnd_bind('<<Drop>>', self.on_drop)
        self.queue_tree.bind("<Double-1>", self.on_double_click)

        # ステータスバーは上部のプログレスエリアに移動しました

    # ------------------------------------------------------------------ #
    #  エンジン / 言語 変更ハンドラ
    # ------------------------------------------------------------------ #

    def on_engine_change(self, _event=None):
        """エンジン切替時に言語・モデルリストを更新"""
        engine = self.engine.get()
        if engine == 'moonshine':
            if not MOONSHINE_AVAILABLE:
                messagebox.showerror(
                    "エラー",
                    "moonshine の依存ライブラリがインストールされていません。\n"
                    "pip install transformers torch を実行してください。"
                )
                self.engine.set('faster-whisper')
                return
            # 言語を moonshine 対応リストに切替
            self.lang_combo['values'] = MOONSHINE_LANGS
            if self.language.get() not in MOONSHINE_LANGS:
                self.language.set('ja')
            self.lang_combo.config(state='readonly')
            # 言語に応じてモデルサイズを更新
            self._update_moonshine_model_combo()
        else:
            # faster-whisper に戻す
            self.lang_combo['values'] = WHISPER_LANGS
            self.lang_combo.config(state='readonly')
            self.model_combo['values'] = WHISPER_MODELS
            if self.model_size.get() not in WHISPER_MODELS:
                self.model_size.set('base')

    def on_lang_change(self, _event=None):
        """言語変更時（moonshine のみ）モデルサイズを更新"""
        if self.engine.get() == 'moonshine':
            self._update_moonshine_model_combo()

    def _update_moonshine_model_combo(self):
        """moonshine のモデルサイズリストを言語に合わせて更新"""
        lang = self.language.get()
        if lang == 'en':
            self.model_combo['values'] = MOONSHINE_SIZES_ALL
            if self.model_size.get() not in MOONSHINE_SIZES_ALL:
                self.model_size.set('tiny')
        else:
            # ja / ko : tiny のみ
            self.model_combo['values'] = MOONSHINE_SIZES_TINY
            self.model_size.set('tiny')

    # ------------------------------------------------------------------ #
    #  その他 UI ハンドラ
    # ------------------------------------------------------------------ #

    def on_double_click(self, event):
        item_id = self.queue_tree.identify_row(event.y)
        if item_id and os.path.exists(item_id):
            try:
                os.startfile(os.path.dirname(item_id))
            except Exception as e:
                print(f"Error opening folder: {e}")

    def log(self, message):
        self.gui_queue.put(("log", message))

    def _log_internal(self, message):
        self.log_text.configure(state='normal')
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state='disabled')

    def on_drop(self, event):
        files = self.parse_drop_files(event.data)
        if files:
            self.add_files_to_queue(files)

    def parse_drop_files(self, data):
        if data.startswith('{') and data.endswith('}'):
            files = [f.strip('{}') for f in data.split('} {')]
            if len(files) == 1:
                files[0] = files[0].strip('{}')
            return files
        return data.split()

    def add_files_dialog(self):
        filetypes = [("Media Files", "*.mp4 *.mp3 *.wav *.m4a *.mkv *.mov *.flv"),
                     ("All Files", "*.*")]
        files = filedialog.askopenfilenames(title="ファイルを選択", filetypes=filetypes)
        if files:
            self.add_files_to_queue(files)

    def add_files_to_queue(self, files):
        count = 0
        for f in files:
            exists = any(
                self.queue_tree.item(item)['values'][1] == f
                for item in self.queue_tree.get_children()
            )
            if not exists:
                self.queue_items.append(f)
                self.queue_tree.insert("", tk.END, iid=f, values=("待ち", f, "", ""))
                count += 1
        self.update_start_button_state()
        if count > 0:
            self._log_internal(f"{count} 個のファイルをキューに追加しました")

    def remove_selected_files(self):
        for item in self.queue_tree.selection():
            if item in self.queue_items:
                self.queue_items.remove(item)
            self.queue_tree.delete(item)
        self.update_start_button_state()

    def update_tree_item(self, file_path, status=None, length=None, time_val=None):
        if self.queue_tree.exists(file_path):
            vals = list(self.queue_tree.item(file_path)['values'])
            if status   is not None: vals[0] = status
            if length   is not None: vals[2] = length
            if time_val is not None: vals[3] = time_val
            self.queue_tree.item(file_path, values=vals)

    def update_start_button_state(self):
        if self.is_running:
            self.start_btn.config(state='disabled')
            self.stop_btn.config(state='normal')
        elif self.queue_items and (self.output_srt.get() or self.output_txt.get()):
            self.start_btn.config(state='normal')
            self.stop_btn.config(state='disabled')
        else:
            self.start_btn.config(state='disabled')
            self.stop_btn.config(state='disabled')

    def start_process(self):
        if self.is_running:
            return
        if not self.queue_items:
            messagebox.showinfo("情報", "キューにファイルがありません")
            return
        self.is_running = True
        self.stop_requested = False
        self.update_start_button_state()
        self.status_label.config(text="処理開始中...")
        self.progress_var.set(0)
        thread = threading.Thread(target=self.process_queue_thread)
        thread.daemon = True
        thread.start()

    def stop_process(self):
        if self.is_running:
            self.stop_requested = True
            self.status_label.config(text="停止要求中... 現在のファイル完了後に停止します")
            self.log("停止要求を受け付けました。現在のファイル完了後に停止します。")

    # ------------------------------------------------------------------ #
    #  Moonshine 推論 (transformers)
    # ------------------------------------------------------------------ #

    def _transcribe_moonshine(self, model, processor, file_path, file_start_time):
        """Moonshine (transformers) で音声文字起こし（30秒チャンク分割）"""
        CHUNK_SECS = 30
        SR = 16000

        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_f:
            tmp_wav = tmp_f.name
        try:
            proc = subprocess.run(
                ['ffmpeg', '-i', file_path, '-ar', str(SR), '-ac', '1', '-y', tmp_wav],
                capture_output=True
            )
            if proc.returncode != 0:
                raise RuntimeError(
                    f"ffmpeg 変換失敗: {proc.stderr.decode('utf-8', errors='ignore')}"
                )

            import soundfile as sf
            audio, _ = sf.read(tmp_wav, dtype='float32')
            total_samples = len(audio)
            total_duration = total_samples / SR

            token_limit_factor = 13 / SR
            chunk_samples = CHUNK_SECS * SR
            segments = []

            for start_sample in range(0, total_samples, chunk_samples):
                chunk = audio[start_sample:start_sample + chunk_samples]
                chunk_start = start_sample / SR
                chunk_end = min((start_sample + chunk_samples) / SR, total_duration)

                inputs = processor(
                    chunk,
                    return_tensors="pt",
                    sampling_rate=SR
                )
                max_new_tokens = max(
                    10,
                    int((inputs.attention_mask.sum(dim=-1) * token_limit_factor).max().item())
                )
                with torch.no_grad():
                    generated_ids = model.generate(**inputs, max_new_tokens=max_new_tokens)
                text = processor.decode(generated_ids[0], skip_special_tokens=True).strip()

                if text:
                    segments.append(SimpleNamespace(start=chunk_start, end=chunk_end, text=text))

                # プログレス・ETA 更新
                progress = (chunk_end / total_duration) * 100 if total_duration > 0 else 0
                self.gui_queue.put(("progress", progress))
                elapsed = time.time() - file_start_time
                if progress > 0:
                    remaining = elapsed / (progress / 100) - elapsed
                    self.gui_queue.put(("status",
                        f"処理中: {os.path.basename(file_path)} - "
                        f"({self.format_time(elapsed).split('.')[0]} / "
                        f"{self.format_time(remaining).split('.')[0]})"
                    ))

                if self.stop_requested:
                    break

            return segments, total_duration
        finally:
            if os.path.exists(tmp_wav):
                os.unlink(tmp_wav)

    # ------------------------------------------------------------------ #
    #  メイン処理スレッド
    # ------------------------------------------------------------------ #

    def process_queue_thread(self):
        engine     = self.engine.get()
        model_size = self.model_size.get()
        lang       = self.language.get()
        if lang == 'auto':
            lang = None

        self.log(f"エンジン: {engine} / モデル '{model_size}' をロード中...")

        try:
            load_start = time.time()

            if engine == 'moonshine':
                model_id = MOONSHINE_MODEL_MAP.get((lang, model_size))
                if model_id is None:
                    raise ValueError(
                        f"未対応の組み合わせ: 言語={lang}, サイズ={model_size}"
                    )
                self.log(f"HuggingFace モデル: {model_id}")
                moonshine_model     = MoonshineForConditionalGeneration.from_pretrained(model_id)
                moonshine_processor = AutoProcessor.from_pretrained(model_id)
                moonshine_model.eval()
            else:
                whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")

            self.log(f"モデルロード完了 ({time.time() - load_start:.2f}秒)。")

            while True:
                if self.stop_requested:
                    self.log("ユーザーにより処理が停止されました。")
                    break

                target_file = self.queue_items.pop(0) if self.queue_items else None
                if not target_file:
                    break

                if not os.path.exists(target_file):
                    self.log(f"エラー: ファイルが見つかりません: {target_file}")
                    self.gui_queue.put(("file_done", target_file))
                    continue

                self.log(f"処理開始: {os.path.basename(target_file)}")
                self.gui_queue.put(("update_tree", {"path": target_file, "status": "処理中"}))
                self.gui_queue.put(("status", f"処理中: {os.path.basename(target_file)}"))
                self.gui_queue.put(("progress", 0))

                file_start_time = time.time()
                try:
                    if engine == 'moonshine':
                        segments_list, duration = self._transcribe_moonshine(
                            moonshine_model, moonshine_processor,
                            target_file, file_start_time
                        )
                        aborted = self.stop_requested
                        self.log(f"長さ: {self.format_time(duration)}")
                        self.gui_queue.put(("update_tree", {
                            "path": target_file, "length": self.format_time(duration)
                        }))
                        segments = iter(segments_list)
                    else:
                        segments_gen, info = whisper_model.transcribe(
                            target_file, language=lang, beam_size=5
                        )
                        duration = info.duration
                        aborted = False
                        if info.language_probability > 0:
                            self.log(
                                f"検出言語: {info.language} "
                                f"(確信度: {info.language_probability:.2f}), "
                                f"長さ: {self.format_time(duration)}"
                            )
                            self.gui_queue.put(("update_tree", {
                                "path": target_file, "length": self.format_time(duration)
                            }))
                        segments = segments_gen

                    # 出力ファイルを開く
                    output_base = os.path.splitext(target_file)[0]
                    files_map = {}
                    if self.output_txt.get():
                        files_map['txt'] = open(output_base + ".txt", "w", encoding="utf-8")
                    if self.output_srt.get():
                        files_map['srt'] = open(output_base + ".srt", "w", encoding="utf-8")

                    try:
                        segment_index = 1
                        for segment in segments:
                            start_time = self.format_time(segment.start)
                            end_time   = self.format_time(segment.end)
                            text       = segment.text.strip()

                            if 'txt' in files_map:
                                files_map['txt'].write(
                                    f"[{start_time} -> {end_time}] {text}\n"
                                )
                            if 'srt' in files_map:
                                files_map['srt'].write(
                                    f"{segment_index}\n"
                                    f"{start_time.replace('.', ',')} --> "
                                    f"{end_time.replace('.', ',')}\n"
                                    f"{text}\n\n"
                                )
                            segment_index += 1

                            # faster-whisper はセグメントごとにプログレスを更新
                            if engine == 'faster-whisper' and duration > 0:
                                progress = (segment.end / duration) * 100
                                self.gui_queue.put(("progress", progress))
                                elapsed = time.time() - file_start_time
                                if progress > 0:
                                    remaining = elapsed / (progress / 100) - elapsed
                                    self.gui_queue.put(("status",
                                        f"処理中: {os.path.basename(target_file)} - "
                                        f"({self.format_time(elapsed).split('.')[0]} / "
                                        f"{self.format_time(remaining).split('.')[0]})"
                                    ))
                                if self.stop_requested:
                                    self.gui_queue.put(("status", "停止中..."))
                                    aborted = True
                                    break

                            if self.stop_requested:
                                aborted = True
                                break
                    finally:
                        for f in files_map.values():
                            f.close()

                    if aborted:
                        self.log(f"処理中断: {os.path.basename(target_file)}")
                        self.gui_queue.put(("update_tree", {"path": target_file, "status": "中止"}))
                        continue

                    elapsed_time = time.time() - file_start_time
                    self.gui_queue.put(("progress", 100))
                    self.log(f"完了: {os.path.basename(target_file)} (処理時間: {elapsed_time:.2f}秒)")
                    self.gui_queue.put(("update_tree", {
                        "path": target_file, "time": f"{elapsed_time:.2f}s"
                    }))
                    self.gui_queue.put(("file_done", target_file))

                except Exception as e:
                    self.log(f"エラー ({os.path.basename(target_file)}): {str(e)}")
                    self.gui_queue.put(("file_done", target_file))

        except Exception as e:
            self.log(f"致命的なエラー: {str(e)}")
        finally:
            self.gui_queue.put(("all_finish", None))

    def format_time(self, seconds):
        if seconds is None:
            return "00:00:00"
        hours   = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs    = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"


if __name__ == "__main__":
    app = WhisperApp()
    app.mainloop()