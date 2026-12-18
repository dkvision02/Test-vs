import ctypes
from ctypes import wintypes
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

# ==========================================
# PART 1: 20 MB RAM Worker Logic (Background)
# ==========================================
class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]

def get_current_ram():
    counters = PROCESS_MEMORY_COUNTERS_EX()
    counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
    ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.windll.kernel32.GetCurrentProcess(),
        ctypes.byref(counters),
        counters.cb,
    )
    return counters.WorkingSetSize

def run_ram_worker():
    """Sirf ~20 MB RAM allocate karke silent background mein hold karega"""
    target_bytes = 20 * 1024 * 1024
    allocated_chunks = []
    while get_current_ram() < target_bytes:
        chunk = bytearray(256 * 1024)
        for i in range(0, len(chunk), 4096):
            chunk[i] = 1
        allocated_chunks.append(chunk)
    while True:
        time.sleep(10)


# ==========================================
# PART 2: GUI Controller (Self-Replicator)
# ==========================================
class SelfRamReplicatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("20MB RAM Replicator Controller")
        self.root.geometry("460x340")
        self.root.resizable(False, False)

        self.is_running = False
        self.created_copies = []
        self.processes = []
        self.counter = 1
        self.max_limit = 50  # 50 x 20MB = ~1GB max safety cap

        # Info Header
        self.info_label = tk.Label(
            root,
            text="Self-Replicating 20MB RAM Worker Tool\n(Each instance holds ~20 MB RAM in background)",
            font=("Arial", 9),
            fg="#444"
        )
        self.info_label.pack(pady=(15, 8))

        # Millisecond Delay Inputs
        delay_frame = tk.Frame(root)
        delay_frame.pack(pady=8)

        tk.Label(delay_frame, text="Copy -> Launch Gap (ms):").grid(row=0, column=0, padx=5, pady=3, sticky="e")
        self.copy_delay_var = tk.StringVar(value="250")
        self.entry_copy_delay = tk.Entry(delay_frame, textvariable=self.copy_delay_var, width=8, justify="center")
        self.entry_copy_delay.grid(row=0, column=1, padx=5, pady=3)

        tk.Label(delay_frame, text="Next Instance Gap (ms):").grid(row=1, column=0, padx=5, pady=3, sticky="e")
        self.loop_delay_var = tk.StringVar(value="600")
        self.entry_loop_delay = tk.Entry(delay_frame, textvariable=self.loop_delay_var, width=8, justify="center")
        self.entry_loop_delay.grid(row=1, column=1, padx=5, pady=3)

        # Status Display
        self.status_label = tk.Label(
            root,
            text="Status: Idle | Copies: 0 | Active Workers: 0 (~0 MB)",
            font=("Arial", 10, "bold")
        )
        self.status_label.pack(pady=12)

        # Button 1: Start
        self.btn_start = tk.Button(
            root, text="1. Start Replicating & Launching (20MB each)", bg="#4CAF50", fg="white",
            font=("Arial", 10, "bold"), width=36, command=self.start_all
        )
        self.btn_start.pack(pady=4)

        # Button 2: Stop
        self.btn_stop = tk.Button(
            root, text="2. Stop Replication & Launching", bg="#f44336", fg="white",
            font=("Arial", 10, "bold"), width=36, state=tk.DISABLED, command=self.stop_all
        )
        self.btn_stop.pack(pady=4)

        # Button 3: Cleanup
        self.btn_cleanup = tk.Button(
            root, text="3. Close All Workers & Delete Copies", bg="#FF9800", fg="white",
            font=("Arial", 10, "bold"), width=36, command=self.cleanup_all
        )
        self.btn_cleanup.pack(pady=4)

    def smart_sleep(self, ms):
        end_time = time.time() + (ms / 1000.0)
        while self.is_running and time.time() < end_time:
            time.sleep(0.05)

    def get_launch_command(self, target_path):
        """Agar compiled .exe hai toh direct chalao, agar .py hai toh python interpreter ke saath"""
        if getattr(sys, "frozen", False):
            return [target_path, "--worker"]
        return [sys.executable, target_path, "--worker"]

    def worker(self, copy_delay_ms, loop_delay_ms):
        # Khud ki file path nikalna (.exe ya .py)
        source_file = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
        directory = os.path.dirname(source_file)
        filename, extension = os.path.splitext(os.path.basename(source_file))

        while self.is_running:
            if len(self.created_copies) >= self.max_limit:
                self.root.after(0, self.stop_all)
                self.update_status(f"Status: Max limit ({self.max_limit}) reached!")
                break

            new_name = f"{filename}_worker_{self.counter}{extension}"
            new_path = os.path.join(directory, new_name)

            try:
                # Step 1: Khud ko replicate karo
                shutil.copy2(source_file, new_path)
                self.created_copies.append(new_path)

                self.smart_sleep(copy_delay_ms)
                if not self.is_running:
                    break

                # Step 2: Replicated copy ko --worker mode mein launch karo
                proc = subprocess.Popen(self.get_launch_command(new_path))
                self.processes.append(proc)

                active = len(self.processes)
                self.counter += 1
                self.update_status(
                    f"Status: Running... | Copies: {len(self.created_copies)} | Workers: {active} (~{active * 20} MB)"
                )
            except Exception as e:
                self.root.after(0, self.stop_all)
                self.update_status(f"Error: {e}")
                break

            self.smart_sleep(loop_delay_ms)

    def update_status(self, text):
        self.root.after(0, lambda: self.status_label.config(text=text))

    def start_all(self):
        try:
            copy_ms = max(50, int(self.copy_delay_var.get()))
            loop_ms = max(100, int(self.loop_delay_var.get()))
        except ValueError:
            messagebox.showerror("Error", "Delay values mein sirf valid numbers (ms) daal!")
            return

        if not self.is_running:
            self.is_running = True
            self.btn_start.config(state=tk.DISABLED)
            self.btn_cleanup.config(state=tk.DISABLED)
            self.entry_copy_delay.config(state=tk.DISABLED)
            self.entry_loop_delay.config(state=tk.DISABLED)
            self.btn_stop.config(state=tk.NORMAL)

            threading.Thread(target=self.worker, args=(copy_ms, loop_ms), daemon=True).start()

    def stop_all(self):
        self.is_running = False
        self.btn_start.config(state=tk.NORMAL)
        self.btn_cleanup.config(state=tk.NORMAL)
        self.entry_copy_delay.config(state=tk.NORMAL)
        self.entry_loop_delay.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        active = len(self.processes)
        self.update_status(
            f"Status: Stopped | Copies: {len(self.created_copies)} | Workers: {active} (~{active * 20} MB)"
        )

    def cleanup_all(self):
        if not self.created_copies and not self.processes:
            messagebox.showinfo("Info", "Close ya delete karne ke liye kuch nahi hai.")
            return

        closed_count = 0
        for proc in list(self.processes):
            try:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=2)
                closed_count += 1
            except Exception:
                try:
                    proc.kill()
                    closed_count += 1
                except Exception:
                    pass
        self.processes.clear()

        time.sleep(0.5)

        deleted_count = 0
        failed_files = []
        for path in list(self.created_copies):
            try:
                if os.path.exists(path):
                    os.remove(path)
                self.created_copies.remove(path)
                deleted_count += 1
            except Exception:
                failed_files.append(path)

        if not failed_files:
            self.counter = 1

        self.update_status(
            f"Status: Cleaned | Remaining Copies: {len(self.created_copies)} | Workers: 0 (~0 MB)"
        )

        if failed_files:
            messagebox.showwarning(
                "Partial Cleanup",
                f"{closed_count} workers close hue aur {deleted_count} files delete hui.\n"
                f"{len(failed_files)} files abhi lock hain—ek baar phir Button 3 dabana."
            )
        else:
            messagebox.showinfo(
                "Done",
                f"{closed_count} workers close aur {deleted_count} replicated .exe delete ho gayi!"
            )

if __name__ == "__main__":
    # Agar --worker flag ke saath launch hua hai toh GUI mat kholo, sirf 20MB RAM hold karo
    if "--worker" in sys.argv:
        run_ram_worker()
    else:
        root = tk.Tk()
        app = SelfRamReplicatorApp(root)
        root.mainloop()
