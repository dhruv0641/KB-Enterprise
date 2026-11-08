"""Active batch processing queue page with progress tracking, pause/resume/cancel controls."""

from __future__ import annotations
import time
from pathlib import Path
from typing import Optional
from PySide6.QtCore import QObject, QThread, Qt, Signal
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
            self.log_message.emit(f"Starting batch execution for project {self.project_id}...")
            result = self.engine.run_job(
                project_id=self.project_id,
                progress_callback=lambda info: self.progress.emit(info),
            )
            self.finished.emit(result)
        except Exception as e:
            self.log_message.emit(f"Error during batch execution: {str(e)}")
            self.finished.emit({"status": "failed", "error": str(e)})

class QueuePage(QWidget):
    """Processing Queue page monitoring active batch generation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_project_id: Optional[str] = None
        self.engine = JobEngine()
        self.worker_thread: Optional[QThread] = None
        self.worker: Optional[BatchWorker] = None
        self.start_time: float = 0.0

        self._init_ui()
        event_bus.subscribe("output_completed", self._on_output_completed)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 20)
        layout.setSpacing(16)

        # Header
        h1 = QLabel("Batch Processing Queue")
        h1.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        layout.addWidget(h1)

        # Status Card
        card = QFrame()
        card.setStyleSheet("background-color: #181B20; border: 1px solid #282D35; border-radius: 8px; padding: 16px;")
        card_vbox = QVBoxLayout(card)
        card_vbox.setSpacing(12)

        info_row = QHBoxLayout()
        self.proj_lbl = QLabel("Project: None")
        self.proj_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #FFFFFF;")
        self.status_lbl = QLabel("Status: Idle")
        self.status_lbl.setStyleSheet("font-size: 13px; color: #9CA3AF;")
        self.eta_lbl = QLabel("ETA: --:--")
        self.eta_lbl.setStyleSheet("font-size: 13px; color: #60A5FA;")

        info_row.addWidget(self.proj_lbl)
        info_row.addStretch()
        info_row.addWidget(self.status_lbl)
        info_row.addSpacing(20)
        info_row.addWidget(self.eta_lbl)
        card_vbox.addLayout(info_row)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        card_vbox.addWidget(self.progress_bar)

        # Metrics Row
        metrics_row = QHBoxLayout()
        self.completed_lbl = QLabel("Completed: 0 / 0")
        self.phase_lbl = QLabel("Phase: Idle")
        self.elapsed_lbl = QLabel("Elapsed: 0s")
        for lbl in [self.completed_lbl, self.phase_lbl, self.elapsed_lbl]:
            lbl.setStyleSheet("color: #9CA3AF; font-size: 12px;")
            metrics_row.addWidget(lbl)
            metrics_row.addSpacing(20)
        metrics_row.addStretch()
        card_vbox.addLayout(metrics_row)

        layout.addWidget(card)

        # Control Buttons
        btn_layout = QHBoxLayout()
        self.pause_btn = QPushButton("Pause")
        self.resume_btn = QPushButton("Resume")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setStyleSheet("background-color: #DC2626; color: white;")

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

        # Event Log Terminal
        log_title = QLabel("Generation Activity Log")
        log_title.setStyleSheet("font-size: 14px; font-weight: 600; color: #D1D5DB; margin-top: 10px;")
        layout.addWidget(log_title)

        self.log_terminal = QPlainTextEdit()
        self.log_terminal.setReadOnly(True)
        self.log_terminal.setStyleSheet(
            "background-color: #0E1013; color: #10B981; font-family: 'Consolas', monospace; font-size: 12px; border: 1px solid #282D35; border-radius: 6px;"
        )
        layout.addWidget(self.log_terminal, 1)

    def start_batch(self, project_id: str) -> None:
        """Start a batch execution in the worker thread."""
        self.current_project_id = project_id
        project = project_service.get_project(project_id)

        self.proj_lbl.setText(f"Project: {project.data['name']} ({project_id})")
        self.status_lbl.setText("Status: Running")
        self.pause_btn.setEnabled(True)
        self.cancel_btn.setEnabled(True)
        self.resume_btn.setEnabled(False)

        self.start_time = time.time()
        self.log_terminal.appendPlainText(f"=== Project Initialized: {project.data['name']} ===")

        # Create QThread and BatchWorker
        self.worker_thread = QThread()
        self.worker = BatchWorker(project_id, self.engine)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_worker_progress)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.log_message.connect(lambda msg: self.log_terminal.appendPlainText(msg))

        self.worker_thread.start()

    def _on_worker_progress(self, info: dict) -> None:
        comp = info["completed"]
        tot = info["total"]
        pct = info["percentage"]
        eta = info["eta_seconds"]

        self.progress_bar.setValue(pct)
        self.completed_lbl.setText(f"Completed: {comp} / {tot}")
        self.eta_lbl.setText(f"ETA: {eta // 60:02d}:{eta % 60:02d}")

        elapsed_sec = int(time.time() - self.start_time)
        self.elapsed_lbl.setText(f"Elapsed: {elapsed_sec}s")
        self.phase_lbl.setText(f"Phase: Verified sequence {comp} output")

    def _on_output_completed(self, event: StudioEvent) -> None:
        self.log_terminal.appendPlainText(
            f"[{event.timestamp[11:19]}] [VERIFIED] {event.message}"
        )

    def _on_worker_finished(self, result: dict) -> None:
        self.status_lbl.setText(f"Status: {result.get('status', 'Finished').capitalize()}")
        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.log_terminal.appendPlainText(f"=== Batch Complete: {result} ===")

        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.quit()
            self.worker_thread.wait()

    def _pause_batch(self) -> None:
        self.engine.request_pause()
        self.status_lbl.setText("Status: Pausing...")
        self.pause_btn.setEnabled(False)
        self.resume_btn.setEnabled(True)

    def _resume_batch(self) -> None:
        if self.current_project_id:
            self.status_lbl.setText("Status: Resuming...")
            self.start_batch(self.current_project_id)

    def _cancel_batch(self) -> None:
        self.engine.request_cancel()
        self.status_lbl.setText("Status: Cancelling...")
        self.cancel_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)

