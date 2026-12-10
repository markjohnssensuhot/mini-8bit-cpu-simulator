"""
test_cpu.py
Automated unit tests AND live diagnostic checker for the Mini 8-Bit CPU Simulator.

Run anytime (especially during live debugging) to pinpoint which file/method broke:
    python test_cpu.py
"""

import tkinter as tk
import unittest

from cpu import (
    CPU,
    CPUError,
    MEMORY_SIZE,
    STATUS_ERROR,
    STATUS_HALTED,
    STATUS_READY,
    STATUS_RUNNING,
    to_8bit_binary,
)
from instruction_parser import InstructionError, InstructionParser
from main import CPUSimulatorGUI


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
            "LOAD R1, +10", "LOAD R1, -0", "LOAD R1, abc", "LOAD R1, 12.5",
            "LOAD R1, \u00b2", "LOAD R1, \u0661", "LOAD R1, ", "LOAD, R1, 10",
            "ADD R1, R2", "SUB R1, R2, R3, R0", "STORE R1, -5",
            "STORE R1, +5", "HALT 1", "   ; only comment   ",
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

    def test_boundary_values_and_self_aliasing(self):
        """Verify 0/255 boundaries for LOAD & STORE and self-aliasing ADD/SUB."""
        self.cpu.load_program(
            "LOAD R0, 0\n"
            "LOAD R3, 255\n"
            "STORE R0, 0\n"
            "STORE R3, 255\n"
            "LOAD R1, 150\n"
            "ADD R1, R1, R1\n"
            "SUB R1, R1, R1\n"
            "HALT"
        )
        self.cpu.run()
        self.assertEqual(self.cpu.registers["R0"], 0)
        self.assertEqual(self.cpu.registers["R3"], 255)
        self.assertEqual(self.cpu.memory[0], 0)
        self.assertEqual(self.cpu.memory[255], 255)
        self.assertEqual(self.cpu.registers["R1"], 0)
        self.assertEqual(self.cpu.status, STATUS_HALTED)

    def test_run_without_program_logs_error_status(self):
        """Calling cpu.run() with no program must set STATUS_ERROR and log it."""
        self.assertFalse(self.cpu.run())
        self.assertEqual(self.cpu.status, STATUS_ERROR)
        self.assertIn("CPU STATUS: ERROR.", self.cpu.execution_log)

    def test_binary_conversion_helper(self):
        """Verify 8-bit zero-padded binary formatting."""
        self.assertEqual(to_8bit_binary(0), "00000000")
        self.assertEqual(to_8bit_binary(10), "00001010")
        self.assertEqual(to_8bit_binary(15), "00001111")
        self.assertEqual(to_8bit_binary(255), "11111111")


class TestCPUSimulatorGUI(unittest.TestCase):
    """Regression tests for GUI state transitions, controls, and scrolling."""

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tkinter display unavailable: {exc}")
        self.root.withdraw()
        self.app = CPUSimulatorGUI(self.root)
        self.root.update()

    def tearDown(self):
        if hasattr(self, "root") and self.root.winfo_exists():
            self.app._stop_timer()
            self.root.destroy()

    def _set_editor(self, text):
        self.app.editor.delete("1.0", "end")
        self.app.editor.insert("1.0", text)
        self.app._on_editor_key()
        self.root.update()

    def test_gui_step_non_halt_program_halts_cleanly(self):
        """STEP on a program without HALT should finish in HALTED just like RUN."""
        self._set_editor("LOAD R0, 5")
        self.assertTrue(self.app.on_load_program(show_popup=False))
        self.app.on_step(show_popup=False)
        self.root.update()
        self.assertEqual(self.app.cpu.registers["R0"], 5)
        self.assertEqual(self.app.cpu.status, STATUS_HALTED)
        self.assertEqual(str(self.app.step_btn.cget("state")), "disabled")

    def test_gui_failed_load_clears_stale_metadata_and_resets_cleanly(self):
        """Failed load hides stale next instruction, avoids duplicate logs, and RESET recovers."""
        self._set_editor("LOAD R9, 10")
        self.assertFalse(self.app.on_load_program(show_popup=False))
        self.assertFalse(self.app.on_load_program(show_popup=False))
        self.root.update()

        self.assertEqual(self.app.cpu.status, STATUS_ERROR)
        self.assertEqual(self.app.next_instr_label.cget("text"), "None (Fix Program Error)")
        self.assertEqual(str(self.app.run_btn.cget("state")), "disabled")
        # Repeated failed loads must not accumulate duplicate error logs
        error_lines = [ln for ln in self.app.cpu.execution_log if ln.startswith("[ERROR]")]
        self.assertEqual(len(error_lines), 1)

        # RESET restores READY and re-enables RUN/STEP
        self.app.on_reset()
        self.root.update()
        self.assertEqual(self.app.cpu.status, STATUS_READY)
        self.assertEqual(str(self.app.run_btn.cget("state")), "normal")
        self.assertEqual(str(self.app.step_btn.cget("state")), "normal")

    def test_gui_editing_after_halt_or_error_reenables_controls(self):
        """Editing the buffer after HALT or ERROR re-enables RUN/STEP and reloads on click."""
        # Run default program to HALT via STEP
        for _ in range(5):
            self.app.on_step(show_popup=False)
        self.root.update()
        self.assertEqual(self.app.cpu.status, STATUS_HALTED)
        self.assertEqual(str(self.app.step_btn.cget("state")), "disabled")

        # Edit editor -> buttons re-enable and editor status shows Modified
        self._set_editor("LOAD R2, 88\nHALT")
        self.assertIn("Modified", self.app.editor_status_label.cget("text"))
        self.assertEqual(str(self.app.step_btn.cget("state")), "normal")

        # Clicking STEP auto-loads and executes the new program
        self.app.on_step(show_popup=False)
        self.root.update()
        self.assertEqual(self.app.cpu.registers["R2"], 88)
        self.assertEqual(self.app.cpu.pc, 1)

    def test_gui_mid_run_edit_not_silently_ignored(self):
        """Editing when PC > 0 must not silently execute stale old instructions."""
        self.app.on_step(show_popup=False)  # PC = 1
        self._set_editor("LOAD R1, 10\nLOAD R2, 5\nSUB R3, R1, R2\nHALT")
        # Without mid-run reload confirmation, STEP refuses to execute stale code
        self.app.on_step(show_popup=False, prompt_mid_run=False)
        self.assertEqual(self.app.cpu.pc, 1)
        self.assertEqual(self.app.cpu.registers["R2"], 0)

    def test_gui_clear_editor_shows_empty_ready_state(self):
        """CLEAR EDITOR shows muted READY (EMPTY) badge and No Program Loaded caption."""
        self.app.editor.delete("1.0", "end")
        self.app.on_clear_editor()
        self.root.update()
        self.assertEqual(self.app.status_badge.cget("text"), "● READY (EMPTY)")
        self.assertEqual(self.app.next_instr_label.cget("text"), "None (No Program Loaded)")
        self.assertEqual(str(self.app.run_btn.cget("state")), "disabled")

    def test_gui_run_schedules_first_step_asynchronously(self):
        """RUN must schedule Step 1 via root.after() instead of executing synchronously."""
        self.app.run_delay_ms.set(100)
        self.app.on_run(show_popup=False)
        # Immediately after on_run(), CPU is RUNNING and PC is still 0 (first step queued)
        self.assertTrue(self.app.is_running)
        self.assertEqual(self.app.cpu.status, STATUS_RUNNING)
        self.assertEqual(self.app.cpu.pc, 0)

        while self.app.is_running:
            self.root.update()
        self.assertEqual(self.app.cpu.status, STATUS_HALTED)
        self.assertEqual(self.app.cpu.registers["R3"], 15)
        self.assertEqual(self.app.cpu.memory[10], 15)

    def test_gui_precision_touchpad_fractional_scroll_works(self):
        """Fractional Windows precision touchpad deltas (e.g. -60) must still scroll."""
        self._set_editor("\n".join(f"LOAD R0, {i}" for i in range(40)))
        self.root.update()
        before = self.app.editor.yview()[0]

        class DummyEvent:
            delta = -60  # Precision touchpad scroll down (< 120)

        self.app._on_editor_wheel(DummyEvent())
        self.root.update()
        after = self.app.editor.yview()[0]
        self.assertGreater(after, before)

    def test_gui_controls_and_registers_not_clipped_at_min_size(self):
        """All 5 buttons, delay slider, and register binary labels must fit at 960x640."""
        self.root.deiconify()
        self.root.geometry("960x640")
        self.root.update_idletasks()
        self.root.update()

        win_y0 = self.root.winfo_rooty()
        win_h = self.root.winfo_height()
        for widget in (
            self.app.run_btn, self.app.step_btn, self.app.reset_btn,
            self.app.load_btn, self.app.clear_btn, self.app.delay_label,
            self.app.register_cards["R3"][3], self.app.log_box,
        ):
            bottom = (widget.winfo_rooty() - win_y0) + widget.winfo_height()
            self.assertGreater(widget.winfo_height(), 5)
            self.assertLessEqual(bottom, win_h)


if __name__ == "__main__":
    unittest.main(verbosity=2)
