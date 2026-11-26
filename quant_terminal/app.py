from __future__ import annotations

import sys
from pathlib import Path

from .config import configure_logging


def main():
    configure_logging()
    try:
        from PySide6.QtCore import QThread, Signal
        from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
            QLabel, QMainWindow, QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
            QTabWidget, QVBoxLayout, QWidget, QLineEdit)
    except ImportError as exc:
        raise SystemExit("Desktop dependencies missing. Install with: pip install -e '.[desktop]'") from exc

    from .data_quality import validate_ohlcv
    from .experiments import ExperimentStore
    from .market_data import BinanceKlineDownloader, load_market_data, save_market_data
    from .strategy_generator import generate_strategies
    from .validation import evaluate_campaign

    class Worker(QThread):
        done = Signal(object)
        failed = Signal(str)
        def __init__(self, fn):
            super().__init__(); self.fn = fn
        def run(self):
            try: self.done.emit(self.fn())
            except Exception as exc: self.failed.emit(f"{type(exc).__name__}: {exc}")

    class MainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Quant Terminal | Deterministic Research")
            self.resize(1250, 800)
            self.frame, self.data_path, self.worker = None, None, None
            self.store = ExperimentStore()
            tabs = QTabWidget()
            tabs.addTab(self._overview(), "Overview")
            tabs.addTab(self._market(), "Market Data")
            tabs.addTab(self._research(), "Strategy Research")
            self.setCentralWidget(tabs)
            self.setStyleSheet("""
                QMainWindow,QWidget { background:#11151b;color:#d9e1eb;font-family:'Segoe UI';font-size:13px }
                QTabWidget::pane { border:1px solid #293241 }
                QTabBar::tab { background:#1b222c;padding:11px 18px;margin:2px }
                QTabBar::tab:selected { background:#26384d;color:#63b3ed }
                QPushButton { background:#2563a6;border:0;border-radius:4px;padding:8px 13px;color:white }
                QPushButton:hover { background:#347fc5 }
                QLineEdit,QComboBox,QSpinBox,QTableWidget { background:#171d25;border:1px solid #303b49;padding:5px }
            """)

        def _overview(self):
            page = QWidget(); layout = QVBoxLayout(page)
            title = QLabel("Quantitative Research Workstation")
            title.setStyleSheet("font-size:24px;font-weight:600;color:#f2f6fa")
            layout.addWidget(title)
            layout.addWidget(QLabel("Research-only • deterministic rules • no AI services • no live order execution"))
            self.status = QLabel("No market dataset loaded. Download public Binance spot candles or load your own OHLCV CSV.")
            self.status.setWordWrap(True); layout.addWidget(self.status)
            layout.addWidget(QLabel("Campaigns are hypothetical. Validate data and execution assumptions; historical performance does not predict future results."))
            layout.addStretch(); return page

        def _market(self):
            page=QWidget(); layout=QVBoxLayout(page); form=QFormLayout()
            self.symbol=QComboBox(); self.symbol.addItems(["BTCUSDT","ETHUSDT","SOLUSDT"])
            self.interval=QComboBox(); self.interval.addItems(["1m","3m","5m","15m","30m","1h","2h","4h","6h","12h","1d","1w"])
            self.start=QLineEdit("2024-01-01"); self.end=QLineEdit("2024-02-01")
            form.addRow("Binance spot symbol",self.symbol); form.addRow("Interval",self.interval)
            form.addRow("Start UTC (YYYY-MM-DD)",self.start); form.addRow("End UTC (YYYY-MM-DD)",self.end)
            layout.addLayout(form)
            row=QHBoxLayout(); download=QPushButton("Download candles"); load=QPushButton("Load CSV…"); validate=QPushButton("Validate dataset")
            row.addWidget(download);row.addWidget(load);row.addWidget(validate);layout.addLayout(row)
            self.market_info=QLabel("Data are stored locally; missing candles are reported, never filled.");self.market_info.setWordWrap(True);layout.addWidget(self.market_info)
            download.clicked.connect(self.download);load.clicked.connect(self.load_csv);validate.clicked.connect(self.validate)
            layout.addStretch();return page

        def _research(self):
            page=QWidget();layout=QVBoxLayout(page);form=QFormLayout()
            self.count=QSpinBox();self.count.setRange(1,500);self.count.setValue(100)
            self.seed=QSpinBox();self.seed.setRange(0,2**31-1);self.seed.setValue(7)
            form.addRow("Unique candidates",self.count);form.addRow("Deterministic seed",self.seed);layout.addLayout(form)
            row=QHBoxLayout();run=QPushButton("Run chronological campaign");export=QPushButton("Export results CSV");row.addWidget(run);row.addWidget(export);layout.addLayout(row)
            self.campaign_status=QLabel("Load and validate a dataset before starting.");layout.addWidget(self.campaign_status)
            self.table=QTableWidget(0,8);self.table.setHorizontalHeaderLabels(["Family","Direction","IS return %","Validation %","OOS %","OOS trades","OOS Sharpe*","Max DD %"]);layout.addWidget(self.table)
            self.results=[];run.clicked.connect(self.run_campaign);export.clicked.connect(self.export_csv)
            layout.addWidget(QLabel("* Sharpe is a per-trade statistic scaled by square root of trade count, not annualized."))
            return page

        def download(self):
            self.market_info.setText("Downloading public Binance spot klines…")
            symbol,interval,start,end=self.symbol.currentText(),self.interval.currentText(),self.start.text(),self.end.text()
            self._start(lambda: (lambda f: (save_market_data(f,symbol,interval),f)[1])(BinanceKlineDownloader().fetch(symbol,interval,start,end)),self._data_loaded)

        def load_csv(self):
            path,_=QFileDialog.getOpenFileName(self,"Load OHLCV CSV","","CSV files (*.csv)")
            if path:
                try:self.data_path=Path(path);self.frame=load_market_data(path);self._show_data()
                except Exception as exc:QMessageBox.critical(self,"Load failed",str(exc))

        def _data_loaded(self, frame):
            self.frame=frame;self._show_data()

        def _show_data(self):
            if self.frame is None:return
            self.market_info.setText(f"Loaded {len(self.frame):,} rows. First: {self.frame.timestamp.iloc[0]}; last: {self.frame.timestamp.iloc[-1]}. Run validation before research.")
            self.status.setText(f"Dataset loaded: {len(self.frame):,} candles ({self.symbol.currentText()} {self.interval.currentText()}).")

        def validate(self):
            if self.frame is None:QMessageBox.information(self,"No data","Download or load an OHLCV file first.");return
            report=validate_ohlcv(self.frame,self.interval.currentText())
            QMessageBox.information(self,"Data quality",f"Valid: {report.valid}\nRows: {report.rows}\nGaps: {report.gaps}\nDuplicates: {report.duplicates}\nErrors: {report.errors}\nWarnings: {report.warnings}")

        def run_campaign(self):
            if self.frame is None:QMessageBox.warning(self,"No data","Load market data first.");return
            report=validate_ohlcv(self.frame)
            if not report.valid:QMessageBox.critical(self,"Invalid data",str(report.errors));return
            frame=self.frame.copy();count=self.count.value();seed=self.seed.value()
            self.campaign_status.setText("Campaign running in background…")
            self._start(lambda:evaluate_campaign(frame,generate_strategies(count,seed),seed=seed),self._campaign_done)

        def _campaign_done(self, results):
            self.results=results;self.campaign_status.setText(f"Completed {len(results)} unique candidates. Ranked on in-sample performance; holdout shown for evaluation.")
            self.table.setRowCount(len(results))
            for r,item in enumerate(results):
                cfg=item["config"]
                values=[cfg["family"],cfg["direction"],item["in_sample_return_pct"],item["validation_return_pct"],item["oos_return_pct"],item["oos_trades"],item["oos_sharpe"],item["oos_max_dd_pct"]]
                for c,value in enumerate(values):self.table.setItem(r,c,QTableWidgetItem(str(round(value,3) if isinstance(value,float) else value)))
            symbol=self.symbol.currentText();interval=self.interval.currentText()
            experiment_id=self.store.save_campaign(symbol,interval,self.seed.value(),self.count.value(),{"fee_rate":.001,"slippage":.0005},results)
            self.campaign_status.setText(f"Saved experiment {experiment_id}; {len(results)} unique candidates evaluated.")

        def export_csv(self):
            if not self.results:QMessageBox.information(self,"No results","Run a campaign first.");return
            path,_=QFileDialog.getSaveFileName(self,"Export campaign","research_results.csv","CSV files (*.csv)")
            if path:
                import pandas as pd
                pd.json_normalize(self.results).to_csv(path,index=False)

        def _start(self, fn, callback):
            if self.worker and self.worker.isRunning():QMessageBox.warning(self,"Busy","A background job is already running.");return
            self.worker=Worker(fn);self.worker.done.connect(callback);self.worker.failed.connect(self._error);self.worker.start()
        def _error(self,message):
            self.market_info.setText(message);self.campaign_status.setText(message);QMessageBox.critical(self,"Task failed",message)

    app=QApplication(sys.argv);window=MainWindow();window.show();return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
