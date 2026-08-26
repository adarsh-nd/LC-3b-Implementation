SIM = verilator
TOPLEVEL_LANG = verilog
EXTRA_ARGS += --sv

# rtl/ is the synthesizable design. tb/ is simulation only and must be kept
# out of any synthesis file list.
RTL_SOURCES = $(PWD)/rtl/addr_alu.sv \
              $(PWD)/rtl/alu.sv \
              $(PWD)/rtl/fetch.sv \
              $(PWD)/rtl/decode.sv \
              $(PWD)/rtl/register_file.sv \
              $(PWD)/rtl/execute.sv \
              $(PWD)/rtl/mem_access.sv \
              $(PWD)/rtl/coherence_bus.sv \
              $(PWD)/rtl/cache_control.sv \
              $(PWD)/rtl/cache.sv \
              $(PWD)/rtl/core.sv \
              $(PWD)/rtl/multicore.sv

TB_SOURCES  = $(PWD)/tb/main_memory.sv \
              $(PWD)/tb/tb_top.sv

VERILOG_SOURCES = $(RTL_SOURCES) $(TB_SOURCES)

TOPLEVEL = tb_top
MODULE = verification.test_core,verification.test_golden,verification.test_multicore

include $(shell cocotb-config --makefiles)/Makefile.sim
