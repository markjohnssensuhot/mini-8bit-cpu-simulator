# Mini 8-Bit CPU Simulator

An educational desktop application built with Python 3 and Tkinter (`ttk`) that simulates a simplified **8-bit Central Processing Unit (CPU)**. Designed for Computer Engineering coursework and live classroom demonstrations, it visualizes the **Fetch–Decode–Execute** cycle, 8-bit unsigned arithmetic, registers, 256-byte memory, Program Counter (PC), and real-time execution logging.

---

## Features

- **Simplified 8-Bit CPU Architecture**: 4 general-purpose registers (`R0`–`R3`), 256 memory locations (`0`–`255`), and an accurate Program Counter (`PC`).
- **True Fetch–Decode–Execute Cycle**: Clearly separated `fetch()`, `decode()`, `execute()`, and `update_pc()` methods.
- **5 Core Instructions**: `LOAD`, `ADD`, `SUB`, `STORE`, and `HALT` with semicolon (`;`) comment support.
- **8-Bit Unsigned Arithmetic**: Automatic modulo-256 wrap-around for overflow (`ADD`) and underflow (`SUB`).
- **Dark-Themed Classroom GUI**: Line-numbered editor, live instruction highlighting, register/memory change highlights, adjustable continuous `RUN` speed, single-step `STEP`, `RESET`, and color-coded execution logs.
- **Zero External Dependencies**: Uses only Python's standard library (`tkinter`, `ttk`, `unittest`).

---

## Installation & Running on Windows

### Requirements
- **Python 3.8+** (standard Windows installer from [python.org](https://www.python.org/downloads/) includes Tkinter by default).

### How to Run the Simulator
1. Open **Command Prompt** or **PowerShell** inside the project folder (e.g., `mini_8bit_cpu_simulator` or your cloned/extracted repository directory).
2. Run:
   ```bash
   python main.py
   ```

### How to Run Automated Unit & GUI Tests
```bash
python -m unittest test_cpu.py -v
```

### Building the Standalone Windows Executable (`.exe`)
Build artifacts (`dist/`, `build/`, `*.spec`) are excluded from version control via `.gitignore`. To build a standalone Windows executable locally (requires PyInstaller: `pip install pyinstaller`):
```bash
python -m PyInstaller --onefile --windowed --clean --icon=app_icon.ico --add-data "app_icon.ico;." --name Mini8BitCPUSimulator main.py
```
The compiled executable will be created at `dist/Mini8BitCPUSimulator.exe` and can run on Windows without a Python installation.

---

## Project File Structure

| File | Responsibility |
|---|---|
| `main.py` | Entry point and dark-themed Tkinter/`ttk` GUI (`CPUSimulatorGUI`). |
| `cpu.py` | Core 8-bit CPU engine (`CPU`), registers, 256-byte memory, PC, Fetch–Decode–Execute cycle, and instruction handlers. |
| `instruction_parser.py` | Assembly syntax parsing, operand validation, comment stripping, and line-numbered `InstructionError` reporting (`InstructionParser`). |
| `app_icon.ico` | Custom multi-resolution `8bit CPU` icon used by the Tkinter window and PyInstaller `.exe`. |
| `test_cpu.py` | Automated `unittest` suite covering all 10 required CPU scenarios, edge cases, and GUI state-machine regression tests. |
| `README.md` | Documentation, instruction reference, architecture overview, and walkthrough. |
| `.gitignore` | Excludes Python caches, virtual environments, and PyInstaller build outputs (`dist/`, `build/`, `*.spec`). |

---

## CPU Architecture

### 1. General-Purpose Registers (`R0`–`R3`)
- Four 8-bit unsigned registers: `R0`, `R1`, `R2`, `R3`.
- Each initializes to `0` and stores an integer from `0` to `255` (`00000000` to `11111111` in binary).

### 2. Program Counter (`PC`)
- **Convention**: `PC` always holds the index of the **next instruction to fetch and execute**.
- Initializes to `0`.
- Increments by `1` after each instruction executes (including `HALT`, so after a 5-instruction program at indices `0–4`, `PC = 5` and `STATUS = HALTED`).
- Prevents out-of-range instruction fetches and blocks execution once `HALTED`.

### 3. Memory (`256 Bytes`)
- 256 memory addresses: `0` through `255`.
- Every location initializes to `0` and holds an 8-bit unsigned integer (`0`–`255`).
- Updated immediately when `STORE` executes.

### 4. CPU Status Values
- **READY** (Green): Program loaded and ready to execute.
- **RUNNING** (Blue): Continuous execution in progress.
- **HALTED** (Amber): `HALT` executed (or end of program reached); further execution blocked until `RESET` or `LOAD PROGRAM`.
- **ERROR** (Red): Syntax validation error or runtime error detected; CPU state is protected.

---

## Instruction Set Reference

Comments start with `;` and blank lines are ignored.

| Instruction | Syntax | Description | Example |
|---|---|---|---|
| **LOAD** | `LOAD dest_reg, value` | Load an immediate integer (`0–255`) into `dest_reg` (`R0–R3`). | `LOAD R1, 10` |
| **ADD** | `ADD dest, src1, src2` | Compute `(src1 + src2) % 256` and store in `dest`. | `ADD R3, R1, R2` |
| **SUB** | `SUB dest, src1, src2` | Compute `(src1 - src2) % 256` and store in `dest`. | `SUB R3, R1, R2` |
| **STORE** | `STORE src_reg, address` | Copy `src_reg` value into `MEMORY[address]` (`0–255`). | `STORE R3, 10` |
| **HALT** | `HALT` | Stop execution and set CPU status to `HALTED`. | `HALT` |

---

## 8-Bit Unsigned Arithmetic (Modulo 256)

An 8-bit unsigned register can only store 256 distinct values: `0` through `255` ($2^8 - 1$).

- **Overflow (`ADD`)**: `result = (source1 + source2) % 256`
  - Example: `200 + 100 = 300` -> `300 % 256 = 44` (`00101100`).
- **Underflow (`SUB`)**: `result = (source1 - source2) % 256`
  - Example: `5 - 10 = -5` -> `-5 % 256 = 251` (`11111011`).

---

## GUI Controls

- **RUN**: Continuously executes instructions using the configured `Run Delay` (100–1500 ms) without freezing the interface.
- **STEP**: Executes exactly one Fetch–Decode–Execute cycle so students can inspect every register, memory cell, PC, and log entry.
- **RESET**: Stops execution, zeroes all registers and memory, sets `PC = 0`, clears the execution log, and returns status to `READY`.
- **LOAD PROGRAM**: Parses and validates all lines in the editor before loading. Invalid programs are rejected with an exact line number and message.
- **CLEAR EDITOR**: Clears the editor after confirmation.
- **Run Delay Slider**: Adjusts continuous `RUN` speed (`100`–`1500 ms`).

---

## Default Sample Program & Expected Results

```asm
LOAD R1, 10
LOAD R2, 5
ADD R3, R1, R2
STORE R3, 10
HALT
```

### Step-by-Step Execution Trace

| Step | PC Before | Instruction | Result | PC After | Status |
|---|---|---|---|---|---|
| Init | `0` | *(none)* | `R0=0, R1=0, R2=0, R3=0, MEM[10]=0` | `0` | `READY` |
| 1 | `0` | `LOAD R1, 10` | `R1 = 10 (00001010)` | `1` | `READY` |
| 2 | `1` | `LOAD R2, 5` | `R2 = 5 (00000101)` | `2` | `READY` |
| 3 | `2` | `ADD R3, R1, R2` | `R3 = 15 (00001111)` | `3` | `READY` |
| 4 | `3` | `STORE R3, 10` | `MEMORY[10] = 15 (00001111)` | `4` | `READY` |
| 5 | `4` | `HALT` | Execution stopped | `5` | `HALTED` |

### Final State
- `R0 = 0`, `R1 = 10`, `R2 = 5`, `R3 = 15`
- `MEMORY[10] = 15` (`00001111`)
- `PC = 5`
- `CPU STATUS = HALTED`
