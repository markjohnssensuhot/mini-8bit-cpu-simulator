"""
instruction_parser.py
Parses and validates assembly instructions for the Mini 8-Bit CPU Simulator.

Supported Instruction Formats:
    LOAD  dest_reg, immediate_value      (dest_reg: R0-R3, value: 0-255)
    ADD   dest_reg, src_reg1, src_reg2   (all registers: R0-R3)
    SUB   dest_reg, src_reg1, src_reg2   (all registers: R0-R3)
    STORE src_reg, memory_address        (src_reg: R0-R3, address: 0-255)
    HALT                                 (no operands)

Quick Repair Guide:
    - Register rules      -> validate_register()
    - 0-255 range rules   -> validate_number()
    - Operand count rules -> split_operands()
    - Instruction syntax  -> parse_line()
    - Multi-line program  -> parse_program()
"""

# ==============================
# PARSER CONSTANTS
# ==============================

VALID_REGISTERS = ("R0", "R1", "R2", "R3")
SUPPORTED_INSTRUCTIONS = ("LOAD", "ADD", "SUB", "STORE", "HALT")

MIN_8BIT_VALUE = 0
MAX_8BIT_VALUE = 255
MIN_MEMORY_ADDRESS = 0
MAX_MEMORY_ADDRESS = 255
COMMENT_SYMBOL = ";"


# ==============================
# CUSTOM ERROR CLASS
# ==============================

class InstructionError(Exception):
    """Raised when an instruction has invalid syntax, register, or numeric range."""

    def __init__(self, message, line_number=None):
        self.line_number = line_number
        if line_number is not None:
            full_message = f"ERROR on line {line_number}:\n{message}"
        else:
            full_message = f"ERROR:\n{message}"
        super().__init__(full_message)


# ==============================
# INSTRUCTION PARSER CLASS
# ==============================

class InstructionParser:
    """Validates single assembly lines and complete multi-line programs."""

    # ------------------------------
    # COMMENT & WHITESPACE CLEANER
    # ------------------------------
    def strip_comment(self, raw_line):
        """Remove everything from ';' to end of line and trim spaces."""
        if COMMENT_SYMBOL in raw_line:
            raw_line = raw_line.split(COMMENT_SYMBOL, 1)[0]
        return raw_line.strip()

    # ------------------------------
    # REGISTER VALIDATION (R0 - R3)
    # ------------------------------
    def validate_register(self, token, line_number=None):
        """
        Check that token is in VALID_REGISTERS ('R0', 'R1', 'R2', 'R3').
        Returns uppercase register name, or raises InstructionError.
        """
        reg = token.strip().upper()
        if reg not in VALID_REGISTERS:
            valid = ", ".join(VALID_REGISTERS)
            raise InstructionError(
                f"Invalid register {token.strip()}.\nValid registers: {valid}.",
                line_number,
            )
        return reg

    # ------------------------------
    # NUMBER RANGE VALIDATION (0-255)
    # ------------------------------
    def validate_number(self, token, label, min_val, max_val, line_number=None):
        """
        Check that token is a valid integer in [min_val, max_val] (0 to 255).
        Returns int value, or raises InstructionError.
        """
        text = token.strip()
        is_negative = text.startswith("-")
        digits = text[1:] if is_negative else text

        # Reject non-ASCII digits, '+' prefixes, '-0', floats, and non-numeric strings
        if not digits or not (digits.isascii() and digits.isdigit()) or (is_negative and int(digits) == 0):
            raise InstructionError(
                f"Invalid numeric format '{text}' for {label}.\n"
                f"Expected an unsigned integer from {min_val} to {max_val}.",
                line_number,
            )

        value = int(text)
        if value < min_val or value > max_val:
            raise InstructionError(
                f"Invalid {label} {value}.\nValid range: {min_val} to {max_val}.",
                line_number,
            )
        return value

    # ------------------------------
    # OPERAND SPLITTING & COUNT CHECK
    # ------------------------------
    def split_operands(self, operand_text, expected_count, syntax_hint, line_number=None):
        """
        Split operand_text by commas, reject empty operands, and verify
        that len(operands) == expected_count.
        """
        if not operand_text.strip():
            raise InstructionError(
                f"Missing operands.\nExpected syntax: {syntax_hint}",
                line_number,
            )

        operands = []
        for part in operand_text.split(","):
            cleaned = part.strip()
            if cleaned == "":
                raise InstructionError(
                    f"Malformed operand list (empty operand near comma).\n"
                    f"Expected syntax: {syntax_hint}",
                    line_number,
                )
            operands.append(cleaned)

        if len(operands) < expected_count:
            raise InstructionError(
                f"Missing operands: expected {expected_count}, got {len(operands)}.\n"
                f"Expected syntax: {syntax_hint}",
                line_number,
            )

        if len(operands) > expected_count:
            raise InstructionError(
                f"Too many operands: expected {expected_count}, got {len(operands)}.\n"
                f"Expected syntax: {syntax_hint}",
                line_number,
            )

        return operands

    # ==============================
    # PARSE SINGLE INSTRUCTION LINE
    # ==============================
    def parse_line(self, raw_line, line_number=None):
        """
        Parse and validate ONE assembly line.
        Returns None for blank/comment lines, or dict:
            {"mnemonic": str, "operands": list, "raw_text": str, "line_number": int}
        """
        clean_line = self.strip_comment(raw_line)
        if not clean_line:
            return None

        # Step 1: Separate instruction name from operands
        parts = clean_line.split(None, 1)
        raw_mnemonic = parts[0]
        if len(parts) > 1:
            operand_text = parts[1]
        else:
            operand_text = ""

        if "," in raw_mnemonic:
            raise InstructionError(
                f"Malformed instruction '{clean_line}'.\n"
                f"Separate the instruction name from operands with a space.",
                line_number,
            )

        mnemonic = raw_mnemonic.upper()

        # Step 2: Validate operands according to instruction type
        if mnemonic == "LOAD":
            # LOAD dest_reg, immediate_value (0-255)
            ops = self.split_operands(operand_text, 2, "LOAD R1, 10", line_number)
            dest = self.validate_register(ops[0], line_number)
            val = self.validate_number(ops[1], "immediate value", MIN_8BIT_VALUE, MAX_8BIT_VALUE, line_number)
            operands = [dest, val]

        elif mnemonic == "ADD":
            # ADD dest_reg, src_reg1, src_reg2
            ops = self.split_operands(operand_text, 3, "ADD R3, R1, R2", line_number)
            dest = self.validate_register(ops[0], line_number)
            src1 = self.validate_register(ops[1], line_number)
            src2 = self.validate_register(ops[2], line_number)
            operands = [dest, src1, src2]

        elif mnemonic == "SUB":
            # SUB dest_reg, src_reg1, src_reg2
            ops = self.split_operands(operand_text, 3, "SUB R3, R1, R2", line_number)
            dest = self.validate_register(ops[0], line_number)
            src1 = self.validate_register(ops[1], line_number)
            src2 = self.validate_register(ops[2], line_number)
            operands = [dest, src1, src2]

        elif mnemonic == "STORE":
            # STORE src_reg, memory_address (0-255)
            ops = self.split_operands(operand_text, 2, "STORE R3, 10", line_number)
            src = self.validate_register(ops[0], line_number)
            addr = self.validate_number(ops[1], "memory address", MIN_MEMORY_ADDRESS, MAX_MEMORY_ADDRESS, line_number)
            operands = [src, addr]

        elif mnemonic == "HALT":
            # HALT (no operands allowed)
            if operand_text.strip():
                raise InstructionError(
                    "Too many operands: HALT takes no operands.\nExpected syntax: HALT",
                    line_number,
                )
            operands = []

        else:
            valid = ", ".join(SUPPORTED_INSTRUCTIONS)
            raise InstructionError(
                f"Unknown instruction '{raw_mnemonic}'.\nValid instructions: {valid}.",
                line_number,
            )

        return {
            "mnemonic": mnemonic,
            "operands": operands,
            "raw_text": clean_line,
            "line_number": line_number,
        }

    # ==============================
    # PARSE COMPLETE PROGRAM
    # ==============================
    def parse_program(self, source_code):
        """Validate every line of a multi-line program before execution."""
        if not source_code:
            raise InstructionError("Program is empty.\nEnter at least one valid instruction.")

        instructions = []
        lines = source_code.splitlines()

        for line_number, raw_line in enumerate(lines, start=1):
            parsed = self.parse_line(raw_line, line_number)
            if parsed is not None:
                instructions.append(parsed)

        if not instructions:
            raise InstructionError("Program is empty.\nEnter at least one valid instruction.")

        return instructions
