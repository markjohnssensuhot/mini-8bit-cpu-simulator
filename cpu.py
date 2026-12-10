"""
cpu.py
Core 8-bit CPU simulation engine for the Mini 8-Bit CPU Simulator.

Architecture Summary:
    - Registers: R0, R1, R2, R3 (unsigned 8-bit: 0 to 255)
    - Memory:    256 locations (addresses 0 to 255, values 0 to 255)
    - PC:        Index of the NEXT instruction to fetch (starts at 0)
    - Cycle:     1. fetch() -> 2. decode() -> 3. execute() -> 4. update_pc()
    - Modulo:    All 8-bit arithmetic wraps with % 256

Quick Repair Map:
    - Reset state         -> reset()
    - LOAD instruction    -> _execute_load()   : registers[dest] = value
    - ADD instruction     -> _execute_add()    : registers[dest] = (val1 + val2) % 256
    - SUB instruction     -> _execute_sub()    : registers[dest] = (val1 - val2) % 256
    - STORE instruction   -> _execute_store()  : memory[addr] = registers[src]
    - HALT instruction    -> _execute_halt()   : status = STATUS_HALTED
    - Cycle stages        -> fetch(), decode(), execute(), update_pc(), step(), run()
"""

from instruction_parser import (
    InstructionError,
    InstructionParser,
    MAX_8BIT_VALUE,
    MIN_8BIT_VALUE,
    VALID_REGISTERS,
)


# ==============================
# CPU CONSTANTS
# ==============================

REGISTER_NAMES = VALID_REGISTERS  # ("R0", "R1", "R2", "R3")
MEMORY_SIZE = 256                 # Memory addresses 0 to 255
BIT_MODULO = 256                  # 8-bit unsigned arithmetic modulo 256

STATUS_READY = "READY"
STATUS_RUNNING = "RUNNING"
STATUS_HALTED = "HALTED"
STATUS_ERROR = "ERROR"


def to_8bit_binary(value):
    """Convert an integer (0-255) into an 8-bit binary string (e.g., 10 -> '00001010')."""
    return format(value % BIT_MODULO, "08b")


class CPUError(Exception):
    """Raised when a runtime CPU error occurs (e.g., out-of-range PC)."""


# ==============================
# MINI 8-BIT CPU CLASS
# ==============================

class CPU:
    """Simulates a simplified 8-bit CPU using a Fetch-Decode-Execute cycle."""

    def __init__(self):
        self.parser = InstructionParser()
        self.program = []
        self.reset()

    # ==============================
    # RESET AND PROGRAM LOADING
    # ==============================

    def reset(self):
        """
        Restore initial CPU state:
            - R0, R1, R2, R3 = 0
            - memory[0..255] = 0
            - pc = 0
            - status = STATUS_READY
            - execution_log = []
        """
        self.registers = {
            "R0": MIN_8BIT_VALUE,
            "R1": MIN_8BIT_VALUE,
            "R2": MIN_8BIT_VALUE,
            "R3": MIN_8BIT_VALUE,
        }
        self.memory = [MIN_8BIT_VALUE] * MEMORY_SIZE
        self.pc = 0
        self.status = STATUS_READY
        self.execution_log = []

        # Track most recent changes for GUI highlighting
        self.last_changed_register = None
        self.last_changed_memory = None
        self.last_executed_pc = None
        self.last_executed_instruction = None
        self.last_executed_line = None
        self.last_error = None

    def load_program(self, source_code):
        """
        Validate every line FIRST using InstructionParser.parse_program().
        If invalid: raises InstructionError and leaves registers/memory untouched.
        If valid:   stores program instructions and calls self.reset().
        """
        parsed_list = self.parser.parse_program(source_code)

        self.program = []
        for item in parsed_list:
            self.program.append({
                "raw_text": item["raw_text"],
                "line_number": item["line_number"],
            })

        self.reset()
        self.execution_log.append(
            f"[SYSTEM] Loaded {len(self.program)} instruction(s). CPU STATUS: {STATUS_READY}."
        )
        return len(self.program)

    # ==============================
    # LOAD INSTRUCTION
    # ==============================

    def _execute_load(self, operands, current_pc):
        """
        Syntax:  LOAD dest_reg, immediate_value
        Inputs:  operands = [dest_reg, value]
        Action:  self.registers[dest_reg] = value
                 self.last_changed_register = dest_reg
        """
        dest_reg = operands[0]
        value = operands[1]

        self.registers[dest_reg] = value
        self.last_changed_register = dest_reg

        self.execution_log.append(f"[PC: {current_pc:02d}] EXECUTE: {dest_reg} = {value}")

    # ==============================
    # ADD INSTRUCTION
    # ==============================

    def _execute_add(self, operands, current_pc):
        """
        Syntax:  ADD dest_reg, src1, src2
        Inputs:  operands = [dest_reg, src1, src2]
        Formula: result = (self.registers[src1] + self.registers[src2]) % BIT_MODULO
        Action:  self.registers[dest_reg] = result
                 self.last_changed_register = dest_reg
        """
        dest_reg = operands[0]
        src1 = operands[1]
        src2 = operands[2]

        val1 = self.registers[src1]
        val2 = self.registers[src2]
        raw_sum = val1 + val2
        result = raw_sum % BIT_MODULO

        self.registers[dest_reg] = result
        self.last_changed_register = dest_reg

        if raw_sum > MAX_8BIT_VALUE:
            self.execution_log.append(
                f"[PC: {current_pc:02d}] EXECUTE: {dest_reg} = ({val1} + {val2}) % 256 = {result} (8-bit overflow)"
            )
        else:
            self.execution_log.append(
                f"[PC: {current_pc:02d}] EXECUTE: {dest_reg} = {val1} + {val2} = {result}"
            )

    # ==============================
    # SUB INSTRUCTION
    # ==============================

    def _execute_sub(self, operands, current_pc):
        """
        Syntax:  SUB dest_reg, src1, src2
        Inputs:  operands = [dest_reg, src1, src2]
        Formula: result = (self.registers[src1] - self.registers[src2]) % BIT_MODULO
        Action:  self.registers[dest_reg] = result
                 self.last_changed_register = dest_reg
        """
        dest_reg = operands[0]
        src1 = operands[1]
        src2 = operands[2]

        val1 = self.registers[src1]
        val2 = self.registers[src2]
        raw_diff = val1 - val2
        result = raw_diff % BIT_MODULO

        self.registers[dest_reg] = result
        self.last_changed_register = dest_reg

        if raw_diff < MIN_8BIT_VALUE:
            self.execution_log.append(
                f"[PC: {current_pc:02d}] EXECUTE: {dest_reg} = ({val1} - {val2}) % 256 = {result} (8-bit underflow)"
            )
        else:
            self.execution_log.append(
                f"[PC: {current_pc:02d}] EXECUTE: {dest_reg} = {val1} - {val2} = {result}"
            )

    # ==============================
    # STORE INSTRUCTION
    # ==============================

    def _execute_store(self, operands, current_pc):
        """
        Syntax:  STORE src_reg, memory_address
        Inputs:  operands = [src_reg, address]
        Action:  self.memory[address] = self.registers[src_reg]
                 self.last_changed_memory = address
        """
        src_reg = operands[0]
        address = operands[1]

        value = self.registers[src_reg]
        self.memory[address] = value
        self.last_changed_memory = address

        self.execution_log.append(
            f"[PC: {current_pc:02d}] EXECUTE: MEMORY[{address}] = {value}"
        )

    # ==============================
    # HALT INSTRUCTION
    # ==============================

    def _execute_halt(self, current_pc):
        """
        Syntax:  HALT
        Action:  self.status = STATUS_HALTED
        """
        self.status = STATUS_HALTED
        self.execution_log.append(
            f"[PC: {current_pc:02d}] EXECUTE: HALT instruction detected."
        )

    # ==============================
    # FETCH-DECODE-EXECUTE CYCLE
    # ==============================

    def fetch(self):
        """
        STAGE 1 (FETCH):
            1. Check program is not empty and 0 <= self.pc < len(self.program).
            2. Read instruction = self.program[self.pc].
            3. Log FETCH and return instruction.
        """
        if not self.program:
            raise CPUError("No program loaded.")
        if self.pc < 0 or self.pc >= len(self.program):
            raise CPUError(
                f"PC ({self.pc}) is out of range (valid: 0 to {len(self.program) - 1})."
            )

        instruction = self.program[self.pc]
        self.execution_log.append(f"[PC: {self.pc:02d}] FETCH: {instruction['raw_text']}")
        return instruction

    def decode(self, instruction):
        """
        STAGE 2 (DECODE):
            1. Parse instruction['raw_text'] using self.parser.parse_line().
            2. Log DECODE and return decoded dict {'mnemonic', 'operands', ...}.
        """
        decoded = self.parser.parse_line(
            instruction["raw_text"], instruction.get("line_number")
        )
        if decoded is None:
            raise CPUError(f"Empty instruction at PC = {self.pc}.")

        self.execution_log.append(
            f"[PC: {self.pc:02d}] DECODE: {decoded['mnemonic']} instruction identified."
        )
        return decoded

    def execute(self, decoded):
        """
        STAGE 3 (EXECUTE):
            Route decoded['mnemonic'] to _execute_load / _execute_add /
            _execute_sub / _execute_store / _execute_halt.
            Returns True if HALT executed, otherwise False.
        """
        mnemonic = decoded["mnemonic"]
        operands = decoded["operands"]
        current_pc = self.pc

        if mnemonic == "LOAD":
            self._execute_load(operands, current_pc)
            return False

        elif mnemonic == "ADD":
            self._execute_add(operands, current_pc)
            return False

        elif mnemonic == "SUB":
            self._execute_sub(operands, current_pc)
            return False

        elif mnemonic == "STORE":
            self._execute_store(operands, current_pc)
            return False

        elif mnemonic == "HALT":
            self._execute_halt(current_pc)
            return True

        else:
            raise CPUError(f"Unsupported instruction '{mnemonic}'.")

    def update_pc(self, halted=False):
        """
        STAGE 4 (PC UPDATE):
            Increment self.pc by 1 (next-instruction convention) and log update.
        """
        self.pc = self.pc + 1
        self.execution_log.append(f"[PC: {self.pc:02d}] PC UPDATED.")
        if halted:
            self.execution_log.append(f"CPU STATUS: {STATUS_HALTED}.")

    def step(self):
        """
        Execute ONE complete cycle:
            Guard: block if STATUS_HALTED or STATUS_ERROR.
            Cycle: fetch() -> decode() -> execute() -> update_pc()
            Update self.status to STATUS_HALTED if halted else STATUS_READY.
        """
        if self.status == STATUS_HALTED:
            self.execution_log.append("[BLOCKED] CPU is HALTED. Reset or load a program first.")
            return False

        if self.status == STATUS_ERROR:
            self.execution_log.append("[BLOCKED] CPU is in ERROR state. Fix program or Reset.")
            return False

        self.last_changed_register = None
        self.last_changed_memory = None
        self.last_error = None
        current_pc = self.pc

        try:
            instruction = self.fetch()            # Stage 1: FETCH
            decoded = self.decode(instruction)    # Stage 2: DECODE
            halted = self.execute(decoded)        # Stage 3: EXECUTE

            self.last_executed_pc = current_pc
            self.last_executed_instruction = instruction["raw_text"]
            self.last_executed_line = instruction.get("line_number")

            self.update_pc(halted=halted)         # Stage 4: PC UPDATE

            if halted:
                self.status = STATUS_HALTED
            else:
                self.status = STATUS_READY
            return True

        except (InstructionError, CPUError) as error:
            self.status = STATUS_ERROR
            self.last_error = str(error)
            self.execution_log.append(f"[ERROR] {error}")
            self.execution_log.append(f"CPU STATUS: {STATUS_ERROR}.")
            return False

    def run(self):
        """Continuously call step() until STATUS_HALTED, STATUS_ERROR, or program end."""
        if self.status == STATUS_HALTED or self.status == STATUS_ERROR:
            return False

        if not self.program:
            self.status = STATUS_ERROR
            self.last_error = "No program loaded."
            self.execution_log.append(f"[ERROR] {self.last_error}")
            self.execution_log.append(f"CPU STATUS: {STATUS_ERROR}.")
            return False

        while self.status != STATUS_HALTED and self.status != STATUS_ERROR:
            if self.pc >= len(self.program):
                self.halt_at_program_end()
                break
            if not self.step():
                return False

        return self.status == STATUS_HALTED

    def halt_at_program_end(self):
        """Safely halt if PC reaches end of a program without an explicit HALT."""
        if self.status != STATUS_HALTED and self.status != STATUS_ERROR:
            if self.pc >= len(self.program):
                self.status = STATUS_HALTED
                self.execution_log.append(f"[PC: {self.pc:02d}] End of program reached.")
                self.execution_log.append(f"CPU STATUS: {STATUS_HALTED}.")

    def get_next_instruction(self):
        """Return the next instruction at PC, or None if halted or past program end."""
        if self.status == STATUS_HALTED:
            return None
        if 0 <= self.pc < len(self.program):
            return self.program[self.pc]
        return None
