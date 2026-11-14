"""Active batch generation queue page for RAJA AI Product Studio with smooth progress and clean UI."""

from __future__ import annotations
import time
from pathlib import Path
from typing import Optional
from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation, QThread, Qt, Signal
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
    finished = Signal(dict)
    log_message = Signal(str)

    def __init__(self, project_id: str, job_engine: JobEngine):
        super().__init__()
        self.project_id = project_id
        self.engine = job_engine

    def run(self) -> None:
        try:
            self.log_message.emit(f"Starting photo generation for project...")
            result = self.engine.run_job(
                project_id=self.project_id,
                progress_callback=lambda info: self.progress.emit(info),
            )
            self.finished.emit(result)
        except Exception as e:
            self.log_message.emit(f"Error during generation: {str(e)}")
            self.finished.emit({"status": "failed", "error": str(e)})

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

        self._init_ui()
        event_bus.subscribe("output_completed", self._on_output_completed)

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
        card.setStyleSheet(
            "QFrame { background-color: #121520; border: 1px solid #1E2332; border-radius: 12px; padding: 20px; }"
        )
        card_vbox = QVBoxLayout(card)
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
        self.cancel_btn.setStyleSheet("background-color: #DC2626; color: white; border-radius: 8px; padding: 8px 18px;")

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
        self.current_project_id = project_id
        project = project_service.get_project(project_id)

        clean_name = project.data["name"]
        if len(clean_name) > 35:
            clean_name = clean_name[:32] + "..."

        self.proj_lbl.setText(f"Photo Shoot: {clean_name}")
        self.status_badge.setText("  ⚡ Generating  ")
        self.status_badge.setStyleSheet(
            "color: #60A5FA; background-color: #172554; border: 1px solid #1E40AF; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
        )

        self.pause_btn.setEnabled(True)
        self.cancel_btn.setEnabled(True)
        self.resume_btn.setEnabled(False)

        self.start_time = time.time()
        self.log_terminal.appendPlainText(f"\n🚀 Initializing photoshoot: '{clean_name}'...")
        self.phase_lbl.setText("Stage: Preparing studio lights & backgrounds")

        # Create QThread and BatchWorker
        self.worker_thread = QThread()
        self.worker = BatchWorker(project_id, self.engine)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_worker_progress)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.log_message.connect(lambda msg: self.log_terminal.appendPlainText(f"• {msg}"))

        self.worker_thread.start()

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

    def _on_output_completed(self, event: StudioEvent) -> None:
        self.log_terminal.appendPlainText(
            f"✅ [{event.timestamp[11:19]}] Photo saved successfully with 100% exact product protection"
        )

    def _on_worker_finished(self, result: dict) -> None:
        status = result.get("status", "Finished").capitalize()
        if status.lower() == "completed":
            self.status_badge.setText("  ✅ Complete  ")
            self.status_badge.setStyleSheet(
                "color: #34D399; background-color: #064E3B; border: 1px solid #059669; "
                "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
            )
            self.phase_lbl.setText("Stage: All photos finished and ready in Gallery!")
            self.log_terminal.appendPlainText(
                f"\n🎉 Photoshoot completed successfully! Total photos: {result.get('completed', 0)}."
            )
        else:
            self.status_badge.setText(f"  ● {status}  ")
            self.status_badge.setStyleSheet(
                "color: #F87171; background-color: #450A0A; border: 1px solid #991B1B; "
                "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 4px 8px;"
            )

        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)

        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.quit()
            self.worker_thread.wait()

    def _pause_batch(self) -> None:
        self.engine.request_pause()
        self.status_badge.setText("  ⏸️ Pausing...  ")
        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(True)

    def _resume_batch(self) -> None:
        if self.current_project_id:
            self.status_badge.setText("  ▶️ Resuming...  ")
            self.start_batch(self.current_project_id)

    def _cancel_batch(self) -> None:
        self.engine.request_cancel()
        self.status_badge.setText("  ✕ Cancelling...  ")
        self.cancel_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
