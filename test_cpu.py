"""
test_cpu.py
Automated unit tests AND live diagnostic checker for the Mini 8-Bit CPU Simulator.

Run anytime (especially during live debugging) to pinpoint which file/method broke:
    python test_cpu.py
"""

import unittest

from cpu import (
    CPU,
    CPUError,
    MEMORY_SIZE,
    STATUS_ERROR,
    STATUS_HALTED,
    STATUS_READY,
    to_8bit_binary,
)
from instruction_parser import InstructionError, InstructionParser


class TestMini8BitCPU(unittest.TestCase):
    """Unit test suite with clear diagnostic hints for every CPU feature."""

    def setUp(self):
        self.cpu = CPU()
        self.parser = InstructionParser()

    # ==============================
    # INITIAL STATE & SAMPLE PROGRAM
    # ==============================

    def test_initial_state(self):
        """Verify registers (R0-R3), 256 memory bytes, PC=0, and STATUS=READY."""
        self.assertEqual(
            self.cpu.registers,
            {"R0": 0, "R1": 0, "R2": 0, "R3": 0},
            "CHECK cpu.py -> reset(): All registers R0-R3 must initialize to 0.",
        )
        self.assertEqual(
            len(self.cpu.memory),
            MEMORY_SIZE,
            "CHECK cpu.py -> reset(): Memory must have 256 locations (0-255).",
        )
        self.assertTrue(
            all(val == 0 for val in self.cpu.memory),
            "CHECK cpu.py -> reset(): All 256 memory locations must initialize to 0.",
        )
        self.assertEqual(
            self.cpu.pc,
            0,
            "CHECK cpu.py -> reset(): Initial PC must be 0.",
        )
        self.assertEqual(
            self.cpu.status,
            STATUS_READY,
            "CHECK cpu.py -> reset(): Initial status must be STATUS_READY.",
        )

    def test_default_sample_program_step_by_step(self):
        """Verify default 5-line sample program at every single step."""
        program = (
            "LOAD R1, 10\n"
            "LOAD R2, 5\n"
            "ADD R3, R1, R2\n"
            "STORE R3, 10\n"
            "HALT"
        )
        self.cpu.load_program(program)

        # Step 1: LOAD R1, 10
        self.assertTrue(self.cpu.step(), "CHECK cpu.py -> step(): Step 1 failed.")
        self.assertEqual(self.cpu.registers["R1"], 10, "CHECK cpu.py -> _execute_load(): R1 should be 10.")
        self.assertEqual(self.cpu.pc, 1, "CHECK cpu.py -> update_pc(): PC should be 1 after instruction 0.")

        # Step 2: LOAD R2, 5
        self.assertTrue(self.cpu.step(), "CHECK cpu.py -> step(): Step 2 failed.")
        self.assertEqual(self.cpu.registers["R2"], 5, "CHECK cpu.py -> _execute_load(): R2 should be 5.")
        self.assertEqual(self.cpu.pc, 2, "CHECK cpu.py -> update_pc(): PC should be 2.")

        # Step 3: ADD R3, R1, R2
        self.assertTrue(self.cpu.step(), "CHECK cpu.py -> step(): Step 3 failed.")
        self.assertEqual(self.cpu.registers["R3"], 15, "CHECK cpu.py -> _execute_add(): R3 should be 10 + 5 = 15.")
        self.assertEqual(self.cpu.pc, 3, "CHECK cpu.py -> update_pc(): PC should be 3.")

        # Step 4: STORE R3, 10
        self.assertTrue(self.cpu.step(), "CHECK cpu.py -> step(): Step 4 failed.")
        self.assertEqual(self.cpu.memory[10], 15, "CHECK cpu.py -> _execute_store(): MEMORY[10] should be 15.")
        self.assertEqual(self.cpu.pc, 4, "CHECK cpu.py -> update_pc(): PC should be 4.")

        # Step 5: HALT
        self.assertTrue(self.cpu.step(), "CHECK cpu.py -> step(): Step 5 (HALT) failed.")
        self.assertEqual(self.cpu.status, STATUS_HALTED, "CHECK cpu.py -> _execute_halt(): Status must be HALTED.")
        self.assertEqual(self.cpu.pc, 5, "CHECK cpu.py -> update_pc(): PC should be 5 after HALT.")

        # Verify Fetch-Decode-Execute log format
        full_log = "\n".join(self.cpu.execution_log)
        self.assertIn("FETCH: LOAD R1, 10", full_log, "CHECK cpu.py -> fetch(): Missing FETCH log entry.")
        self.assertIn("DECODE: ADD instruction identified.", full_log, "CHECK cpu.py -> decode(): Missing DECODE log entry.")
        self.assertIn("EXECUTE: R3 = 10 + 5 = 15", full_log, "CHECK cpu.py -> _execute_add(): Missing EXECUTE log entry.")
        self.assertIn("EXECUTE: MEMORY[10] = 15", full_log, "CHECK cpu.py -> _execute_store(): Missing STORE log entry.")
        self.assertIn("CPU STATUS: HALTED.", full_log, "CHECK cpu.py -> update_pc(): Missing HALTED log entry.")

    # ==============================
    # REQUIRED TEST CASES (1 TO 10)
    # ==============================

    def test_01_load(self):
        """Test 1: LOAD R0, 25 -> R0 = 25."""
        self.cpu.load_program("LOAD R0, 25")
        self.cpu.run()
        self.assertEqual(
            self.cpu.registers["R0"],
            25,
            "CHECK cpu.py -> _execute_load(): registers[dest_reg] = value",
        )
        self.assertEqual(
            self.cpu.pc,
            1,
            "CHECK cpu.py -> update_pc(): PC must increment by 1 after execution.",
        )

    def test_02_add(self):
        """Test 2: LOAD R1, 20; LOAD R2, 30; ADD R3, R1, R2 -> R3 = 50."""
        self.cpu.load_program("LOAD R1, 20\nLOAD R2, 30\nADD R3, R1, R2")
        self.cpu.run()
        self.assertEqual(
            self.cpu.registers["R3"],
            50,
            "CHECK cpu.py -> _execute_add(): registers[dest_reg] = (val1 + val2) % 256",
        )

    def test_03_sub(self):
        """Test 3: LOAD R1, 50; LOAD R2, 20; SUB R3, R1, R2 -> R3 = 30."""
        self.cpu.load_program("LOAD R1, 50\nLOAD R2, 20\nSUB R3, R1, R2")
        self.cpu.run()
        self.assertEqual(
            self.cpu.registers["R3"],
            30,
            "CHECK cpu.py -> _execute_sub(): registers[dest_reg] = (val1 - val2) % 256",
        )

    def test_04_arithmetic_overflow(self):
        """Test 4: (200 + 100) % 256 = 44."""
        self.cpu.load_program("LOAD R1, 200\nLOAD R2, 100\nADD R3, R1, R2")
        self.cpu.run()
        self.assertEqual(
            self.cpu.registers["R3"],
            44,
            "CHECK cpu.py -> _execute_add(): Missing '% BIT_MODULO' (256) for 8-bit overflow!",
        )

    def test_05_arithmetic_underflow(self):
        """Test 5: (5 - 10) % 256 = 251."""
        self.cpu.load_program("LOAD R1, 5\nLOAD R2, 10\nSUB R3, R1, R2")
        self.cpu.run()
        self.assertEqual(
            self.cpu.registers["R3"],
            251,
            "CHECK cpu.py -> _execute_sub(): Missing '% BIT_MODULO' (256) for 8-bit underflow!",
        )

    def test_06_store(self):
        """Test 6: LOAD R1, 75; STORE R1, 20 -> MEMORY[20] = 75."""
        self.cpu.load_program("LOAD R1, 75\nSTORE R1, 20")
        self.cpu.run()
        self.assertEqual(
            self.cpu.memory[20],
            75,
            "CHECK cpu.py -> _execute_store(): memory[address] = registers[src_reg]",
        )

    def test_07_halt_prevents_subsequent_instructions(self):
        """Test 7: Instruction after HALT must not execute."""
        self.cpu.load_program("LOAD R1, 10\nHALT\nLOAD R1, 50")
        self.cpu.run()
        self.assertEqual(
            self.cpu.registers["R1"],
            10,
            "CHECK cpu.py -> _execute_halt() & run(): Instructions after HALT must NOT execute!",
        )
        self.assertEqual(
            self.cpu.status,
            STATUS_HALTED,
            "CHECK cpu.py -> _execute_halt() & step(): Status must stay STATUS_HALTED.",
        )
        self.assertEqual(self.cpu.pc, 2, "CHECK cpu.py -> update_pc(): PC should stop at 2.")

        # Extra step/run after HALT must be blocked safely
        self.assertFalse(
            self.cpu.step(),
            "CHECK cpu.py -> step(): Must return False when status == STATUS_HALTED.",
        )
        self.assertFalse(
            self.cpu.run(),
            "CHECK cpu.py -> run(): Must return False when status == STATUS_HALTED.",
        )
        self.assertEqual(self.cpu.registers["R1"], 10)

    def test_08_invalid_register(self):
        """Test 8: LOAD R5, 10 -> raises InstructionError."""
        with self.assertRaises(
            InstructionError,
            msg="CHECK instruction_parser.py -> validate_register(): Must reject R5.",
        ) as ctx:
            self.cpu.load_program("LOAD R5, 10")
        self.assertIn("Invalid register R5", str(ctx.exception))
        self.assertIn("R0, R1, R2, R3", str(ctx.exception))

    def test_09_invalid_memory_address(self):
        """Test 9: STORE R1, 300 -> raises InstructionError."""
        with self.assertRaises(
            InstructionError,
            msg="CHECK instruction_parser.py -> validate_number(): Must reject address 300 (> 255).",
        ) as ctx:
            self.cpu.load_program("STORE R1, 300")
        self.assertIn("Invalid memory address 300", str(ctx.exception))

    def test_10_invalid_instruction(self):
        """Test 10: MULT R1, R2, R3 -> raises unknown instruction error."""
        with self.assertRaises(
            InstructionError,
            msg="CHECK instruction_parser.py -> parse_line(): Must reject unknown opcode 'MULT'.",
        ) as ctx:
            self.cpu.load_program("MULT R1, R2, R3")
        self.assertIn("Unknown instruction 'MULT'", str(ctx.exception))

    # ==============================
    # ADDITIONAL SAFETY & EDGE TESTS
    # ==============================

    def test_validation_error_does_not_corrupt_cpu_state(self):
        """Invalid programs must never partially modify existing registers or memory."""
        self.cpu.load_program("LOAD R1, 42\nSTORE R1, 5\nHALT")
        self.cpu.run()
        with self.assertRaises(InstructionError):
            self.cpu.load_program("LOAD R1, 10\nLOAD R9, 20")
        self.assertEqual(
            self.cpu.registers["R1"],
            42,
            "CHECK cpu.py -> load_program(): Must validate BEFORE calling reset().",
        )
        self.assertEqual(self.cpu.memory[5], 42)

    def test_comments_blank_lines_and_line_numbers(self):
        """Semicolon comments and blank lines are skipped while preserving error line numbers."""
        program = "; Comment\n\nLOAD R1, 12 ; inline\nLOAD R5, 10\n"
        with self.assertRaises(InstructionError) as ctx:
            self.cpu.load_program(program)
        self.assertEqual(
            ctx.exception.line_number,
            4,
            "CHECK instruction_parser.py -> parse_program(): Track 1-based line_number with enumerate(..., start=1).",
        )

    def test_invalid_operands_and_numeric_formats(self):
        """Reject missing/excess operands, bad numbers, and out-of-range immediates."""
        bad_cases = [
            "LOAD R1", "LOAD R1, 10, 20", "LOAD R1, 256", "LOAD R1, -1",
            "LOAD R1, abc", "LOAD R1, 12.5", "LOAD R1, ", "LOAD, R1, 10",
            "ADD R1, R2", "SUB R1, R2, R3, R0", "STORE R1, -5", "HALT 1",
            "   ; only comment   ",
        ]
        for bad_prog in bad_cases:
            with self.subTest(program=bad_prog):
                with self.assertRaises(
                    InstructionError,
                    msg=f"CHECK instruction_parser.py -> split_operands()/validate_number(): Failed on '{bad_prog}'",
                ):
                    self.cpu.load_program(bad_prog)

    def test_case_insensitive_instructions(self):
        """Lowercase instructions and register names should parse cleanly."""
        self.cpu.load_program("load r0, 7\nload r1, 3\nadd r2, r0, r1\nhalt")
        self.cpu.run()
        self.assertEqual(self.cpu.registers["R2"], 10)
        self.assertEqual(self.cpu.status, STATUS_HALTED)

    def test_reset_restores_initial_state_and_allows_rerun(self):
        """Reset zeroes registers, memory, PC, log, and allows running again."""
        self.cpu.load_program("LOAD R1, 99\nSTORE R1, 12\nHALT")
        self.cpu.run()
        self.cpu.reset()

        self.assertEqual(self.cpu.registers, {"R0": 0, "R1": 0, "R2": 0, "R3": 0})
        self.assertEqual(self.cpu.memory[12], 0)
        self.assertEqual(self.cpu.pc, 0)
        self.assertEqual(self.cpu.status, STATUS_READY)
        self.assertEqual(self.cpu.execution_log, [])

        self.cpu.run()
        self.assertEqual(self.cpu.registers["R1"], 99)
        self.assertEqual(self.cpu.memory[12], 99)

    def test_out_of_range_pc_protection(self):
        """Fetching past the end of the program must raise CPUError / set STATUS_ERROR."""
        self.cpu.load_program("LOAD R0, 5")
        self.assertTrue(self.cpu.step())

        with self.assertRaises(
            CPUError,
            msg="CHECK cpu.py -> fetch(): Must reject PC >= len(self.program).",
        ):
            self.cpu.fetch()

        self.assertFalse(self.cpu.step())
        self.assertEqual(self.cpu.status, STATUS_ERROR)

    def test_binary_conversion_helper(self):
        """Verify 8-bit zero-padded binary formatting."""
        self.assertEqual(to_8bit_binary(0), "00000000")
        self.assertEqual(to_8bit_binary(10), "00001010")
        self.assertEqual(to_8bit_binary(15), "00001111")
        self.assertEqual(to_8bit_binary(255), "11111111")


if __name__ == "__main__":
    unittest.main(verbosity=2)
