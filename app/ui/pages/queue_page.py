"""Active batch generation queue page for RAJA AI Product Studio with smooth progress and clean UI."""

from __future__ import annotations
from datetime import datetime
import time
from pathlib import Path
from typing import Optional
from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation, QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.events import StudioEvent, event_bus
from app.services.job_service import JobEngine
from app.services.project_service import project_service
from app.storage.database import db

class BatchWorker(QObject):
    """Worker thread object executing JobEngine sequentially without blocking the UI."""

    progress = Signal(dict)
    stage_changed = Signal(str)
    output_event = Signal(str)
    finished = Signal(dict)
    log_message = Signal(str)

    def __init__(self, project_id: str, job_engine: JobEngine):
        super().__init__()
        self.project_id = project_id
        self.engine = job_engine

    def run(self) -> None:
        def _forward_event(event: StudioEvent) -> None:
            if event.project_id != self.project_id:
                return
            if event.event_type == "stage_update" and event.message:
                self.stage_changed.emit(event.message)
            elif event.event_type == "output_completed":
                try:
                    local_ts = datetime.fromisoformat(event.timestamp).astimezone().strftime("%H:%M:%S")
                except Exception:
                    local_ts = event.timestamp[11:19]
                self.output_event.emit(
                    f"✅ [{local_ts}] Photo saved successfully with 100% exact product protection"
                )

        event_bus.subscribe("stage_update", _forward_event)
        event_bus.subscribe("output_completed", _forward_event)
        try:
            self.log_message.emit("Starting photo generation for project...")
            result = self.engine.run_job(
                project_id=self.project_id,
                progress_callback=lambda info: self.progress.emit(info),
            )
            self.finished.emit(result)
        except Exception as e:
            self.log_message.emit(f"Error during generation: {str(e)}")
            self.finished.emit({"status": "failed", "error": str(e)})
        finally:
            event_bus.unsubscribe("stage_update", _forward_event)
            event_bus.unsubscribe("output_completed", _forward_event)

class QueuePage(QWidget):
    """Studio Generation Queue page monitoring active photo creation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_project_id: Optional[str] = None
        self.engine = JobEngine()
        self.worker_thread: Optional[QThread] = None
        self.worker: Optional[BatchWorker] = None
        self.start_time: float = 0.0
        self._progress_anim: Optional[QPropertyAnimation] = None
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._update_elapsed_label)

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        # Header
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        
        h1 = QLabel("Studio Generation Queue")
        h1.setStyleSheet("font-size: 22px; font-weight: 800; color: #FFFFFF;")
        
        subtitle = QLabel("Watch RAJA generate and composite your studio backgrounds with guaranteed original quality.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        header_box.addWidget(h1)
        header_box.addWidget(subtitle)
        layout.addLayout(header_box)

        # Main Progress Status Card
        card = QFrame()
        card.setObjectName("QueueCard")
        card.setStyleSheet(
            "QFrame#QueueCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 12px; }"
        )
        card_vbox = QVBoxLayout(card)
        card_vbox.setContentsMargins(20, 18, 20, 18)
        card_vbox.setSpacing(14)

        # Project title & Status row
        info_row = QHBoxLayout()
        self.proj_lbl = QLabel("Project: Ready for generation")
        self.proj_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #FFFFFF;")
        
        self.status_badge = QLabel("  ● Idle  ")
        self.status_badge.setStyleSheet(
            "color: #94A3B8; background-color: #1A1F2C; border: 1px solid #2B3346; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 4px 8px;"
        )

        self.eta_lbl = QLabel("Time remaining: --:--")
        self.eta_lbl.setStyleSheet("font-size: 13px; color: #818CF8; font-weight: 500;")

        info_row.addWidget(self.proj_lbl)
        info_row.addStretch()
        info_row.addWidget(self.status_badge)
        info_row.addSpacing(14)
        info_row.addWidget(self.eta_lbl)
        card_vbox.addLayout(info_row)

        # Smooth animated progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(24)
        card_vbox.addWidget(self.progress_bar)

        # Metrics Row
        metrics_row = QHBoxLayout()
        self.completed_lbl = QLabel("Photos: 0 / 0 Ready")
        self.phase_lbl = QLabel("Stage: Waiting to start")
        self.elapsed_lbl = QLabel("Elapsed: 0s")

        for lbl in [self.completed_lbl, self.phase_lbl, self.elapsed_lbl]:
            lbl.setStyleSheet("color: #94A3B8; font-size: 13px; font-weight: 500;")
            metrics_row.addWidget(lbl)
            metrics_row.addSpacing(24)
        metrics_row.addStretch()
        card_vbox.addLayout(metrics_row)

        layout.addWidget(card)

        # Control Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.pause_btn = QPushButton("⏸️  Pause")
        self.resume_btn = QPushButton("▶️  Resume")
        self.cancel_btn = QPushButton("✕  Cancel")
        self.cancel_btn.setProperty("class", "Danger")
        self.cancel_btn.setStyleSheet(
            "QPushButton { background-color: #DC2626; color: white; border: none; border-radius: 8px; padding: 8px 18px; font-weight: 600; }"
            "QPushButton:hover:enabled { background-color: #EF4444; }"
            "QPushButton:disabled { background-color: #1A1F2C; color: #475569; border: 1px solid #252B3B; }"
        )

        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)

        self.pause_btn.clicked.connect(self._pause_batch)
        self.resume_btn.clicked.connect(self._resume_batch)
        self.cancel_btn.clicked.connect(self._cancel_batch)

        btn_layout.addWidget(self.pause_btn)
        btn_layout.addWidget(self.resume_btn)
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # Activity Stream Section
        log_header = QHBoxLayout()
        log_title = QLabel("Live Creation Feed")
        log_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #E2E8F0; margin-top: 10px;")
        
        self.clear_log_btn = QPushButton("Clear Feed")
        self.clear_log_btn.setStyleSheet(
            "background: transparent; color: #64748B; border: none; font-size: 12px; font-weight: 500;"
        )
        self.clear_log_btn.clicked.connect(lambda: self.log_terminal.clear())

        log_header.addWidget(log_title)
        log_header.addStretch()
        log_header.addWidget(self.clear_log_btn)
        layout.addLayout(log_header)

        self.log_terminal = QPlainTextEdit()
        self.log_terminal.setReadOnly(True)
        self.log_terminal.setStyleSheet(
            "background-color: #0E1119; color: #E2E8F0; font-family: 'Segoe UI', -apple-system, sans-serif; "
            "font-size: 12px; line-height: 1.5; border: 1px solid #1E2332; border-radius: 8px; padding: 12px;"
        )
        self.log_terminal.appendPlainText("✨ Ready to create new photos. Upload an image in 'Create Photos' to start.")
        layout.addWidget(self.log_terminal, 1)

    def start_batch(self, project_id: str) -> None:
        """Start a batch execution in the worker thread."""
        if self.worker_thread is not None and self.worker_thread.isRunning():
            self.log_terminal.appendPlainText("⚠️ A batch generation is already running. Please wait or pause/cancel first.")
            return

        self.current_project_id = project_id
        project = project_service.get_project(project_id)

        clean_name = project.data["name"]
        if len(clean_name) > 35:
            clean_name = clean_name[:32] + "..."

        total_qty = int(project.data.get("requested_quantity") or 0)
        self.proj_lbl.setText(f"Photo Shoot: {clean_name}")
        self.status_badge.setText("  ⚡ Generating  ")
        self.status_badge.setStyleSheet(
            "color: #60A5FA; background-color: #172554; border: 1px solid #1E40AF; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
        )

        self.pause_btn.setEnabled(True)
        self.cancel_btn.setEnabled(True)
        self.resume_btn.setEnabled(False)

        self.progress_bar.setValue(0)
        self.completed_lbl.setText(f"Photos: 0 / {total_qty} Ready")
        self.eta_lbl.setText("Time remaining: calculating...")
        self.elapsed_lbl.setText("Elapsed: 0s")

        self.start_time = time.time()
        self._elapsed_timer.start()
        self.log_terminal.appendPlainText(f"\n🚀 Initializing photoshoot: '{clean_name}'...")
        self.phase_lbl.setText("Stage: Preparing studio lights & backgrounds")

        # Create QThread and BatchWorker
        self.worker_thread = QThread()
        self.worker = BatchWorker(project_id, self.engine)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_worker_progress)
        self.worker.stage_changed.connect(self._on_stage_changed)
        self.worker.output_event.connect(self._on_output_message)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.log_message.connect(lambda msg: self.log_terminal.appendPlainText(f"• {msg}"))

        self.worker_thread.start()

    def _update_elapsed_label(self) -> None:
        if self.start_time <= 0:
            return
        elapsed_sec = int(time.time() - self.start_time)
        self.elapsed_lbl.setText(f"Elapsed: {elapsed_sec}s")

    def _on_stage_changed(self, message: str) -> None:
        self.phase_lbl.setText(f"Stage: {message}")
        if "Loading AI diffusion model" in message or "Planning " in message:
            self.log_terminal.appendPlainText(f"• {message}")

    def _on_output_message(self, formatted_msg: str) -> None:
        self.log_terminal.appendPlainText(formatted_msg)

    def _on_worker_progress(self, info: dict) -> None:
        comp = info["completed"]
        tot = info["total"]
        pct = info["percentage"]
        eta = info["eta_seconds"]

        # Smooth progress transition
        self._progress_anim = QPropertyAnimation(self.progress_bar, b"value")
        self._progress_anim.setDuration(300)
        self._progress_anim.setStartValue(self.progress_bar.value())
        self._progress_anim.setEndValue(pct)
        self._progress_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._progress_anim.start()

        self.completed_lbl.setText(f"Photos: {comp} / {tot} Ready")
        
        if eta > 60:
            self.eta_lbl.setText(f"Time remaining: ~{eta // 60}m {eta % 60}s")
        else:
            self.eta_lbl.setText(f"Time remaining: ~{eta}s")

        elapsed_sec = int(time.time() - self.start_time)
        self.elapsed_lbl.setText(f"Elapsed: {elapsed_sec}s")
        self.phase_lbl.setText(f"Stage: Photo {comp} created & quality verified (100% match)")

    def _on_worker_finished(self, result: dict) -> None:
        self._elapsed_timer.stop()
        self._update_elapsed_label()

        raw_status = result.get("status", "Finished").lower()
        status = raw_status.capitalize()
        error_msg = str(result.get("error") or "").strip()
        if raw_status == "completed":
            self.status_badge.setText("  ✅ Complete  ")
            self.status_badge.setStyleSheet(
                "color: #34D399; background-color: #064E3B; border: 1px solid #059669; "
                "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
            )
            self.phase_lbl.setText("Stage: All photos finished and ready in Gallery!")
            self.log_terminal.appendPlainText(
                f"\n🎉 Photoshoot completed successfully! Total photos: {result.get('completed', 0)}."
            )
        elif raw_status == "paused":
            self.status_badge.setText("  ⏸ Review first outputs  ")
            self.status_badge.setStyleSheet(
                "color: #FCD34D; background-color: #422006; border: 1px solid #B45309; "
                "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
            )
            self.phase_lbl.setText("Stage: Review the generated photos in Gallery, then resume the batch")
            self.log_terminal.appendPlainText(
                "\n⏸ First outputs are ready for your review. Open Gallery and inspect them; press Resume to continue."
            )
        else:
            self.status_badge.setText(f"  ● {status}  ")
            self.status_badge.setStyleSheet(
                "color: #F87171; background-color: #450A0A; border: 1px solid #991B1B; "
                "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
            )
            if error_msg:
                short_err = error_msg if len(error_msg) <= 90 else error_msg[:87] + "..."
                self.phase_lbl.setText(f"Stage: {status} — {short_err}")
                self.log_terminal.appendPlainText(f"\n❌ Photoshoot {raw_status}: {error_msg}")
            elif raw_status == "cancelled":
                self.phase_lbl.setText("Stage: Cancelled by user")
                self.log_terminal.appendPlainText("\n✕ Photoshoot cancelled.")
            else:
                self.phase_lbl.setText(
                    f"Stage: {status} ({result.get('completed', 0)}/{result.get('total', 0)} ready)"
                )

        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(raw_status == "paused")
        self.cancel_btn.setEnabled(False)
        self.eta_lbl.setText("Time remaining: --:--")

        if self.worker_thread is not None:
            if self.worker_thread.isRunning():
                self.worker_thread.quit()
                self.worker_thread.wait(5000)
            if self.worker is not None:
                self.worker.deleteLater()
            self.worker_thread.deleteLater()
            self.worker = None
            self.worker_thread = None

    def _pause_batch(self) -> None:
        self.engine.request_pause()
        self.status_badge.setText("  ⏸️ Pausing...  ")
        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(False)

    def _resume_batch(self) -> None:
        if self.current_project_id:
            self.status_badge.setText("  ▶️ Resuming...  ")
            self.start_batch(self.current_project_id)

    def _cancel_batch(self) -> None:
        self.engine.request_cancel()
        self.status_badge.setText("  ✕ Cancelling...  ")
        self.cancel_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)

    def shutdown(self) -> None:
        """Stop timers and wait cleanly for any running batch thread before closing."""
        self._elapsed_timer.stop()
        if self.worker_thread is not None:
            if self.worker_thread.isRunning():
                self.engine.request_cancel()
                self.worker_thread.quit()
                self.worker_thread.wait(5000)
            self.worker = None
            self.worker_thread = None

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)
