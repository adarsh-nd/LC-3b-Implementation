import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

@cocotb.test()
async def test_reset(dut):
    # start clock
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    
    # apply reset
    dut.reset.value = 1
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.reset.value = 0
    await RisingEdge(dut.clk)
    
    # check PC is 0x3000 after reset
    pc = dut.core.c_a.PC.value
    assert pc == 0x3000, f"PC expected 0x3000, got {pc}"