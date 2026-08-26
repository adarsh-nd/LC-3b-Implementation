import sys

MAX_LINE_LENGTH = 255
MAX_LABEL_LENGTH = 12
MAX_LABELS = 255

DONE = 0
OK = 1
EMPTY_LINE = 2

label_table = {}

# LC-3b literals carry their base as a prefix: # decimal, x hex
def to_num(s):
    s = s.strip()
    if s.startswith('#'):
        return int(s[1:])
    elif s.startswith('x') or s.startswith('X'):
        return int(s[1:], 16)
    else:
        print(f"Error: invalid operand, {s}")
        sys.exit(4)

def parse_line(line):
    # strip comments
    if ';' in line:
        line = line[:line.index(';')]
    line = line.strip().lower()
    if not line:
        return None

    tokens = line.replace(',', ' ').split()
    if not tokens:
        return None

    label = ""
    idx = 0

    # if first token isn't an opcode or pseudo-op, it's a label
    if not is_opcode(tokens[0]) and not tokens[0].startswith('.'):
        label = tokens[0]
        idx = 1

    if idx >= len(tokens):
        return (label, "", "", "", "", "")

    opcode = tokens[idx]; idx += 1
    arg1 = tokens[idx] if idx < len(tokens) else ""; idx += 1
    arg2 = tokens[idx] if idx < len(tokens) else ""; idx += 1
    arg3 = tokens[idx] if idx < len(tokens) else ""; idx += 1
    arg4 = tokens[idx] if idx < len(tokens) else ""; idx += 1

    return (label, opcode, arg1, arg2, arg3, arg4)

# used by the parser to decide whether the first token is a label or an opcode
def is_opcode(op):
    return op in {"add", 
                  "and", 
                  "jmp", 
                  "ldb", 
                  "ldw", 
                  "stb", 
                  "stw", 
                  "lea", 
                  "not", 
                  "xor", 
                  "ret", 
                  "rti", 
                  "lshf", 
                  "rshfa", 
                  "rshfl", 
                  "trap", 
                  "br", 
                  "brn", 
                  "brnz", 
                  "brnp", 
                  "brnzp", 
                  "brz", 
                  "brzp", 
                  "brp", 
                  "jsr", 
                  "jsrr",
                  "halt",
                  "nop"}

def opcode(op):
    match op:
        case "add":
            return 1
        case "and":
            return 5
        case "jmp":
            return 12
        case "jsr":
            return 4
        case "jsrr":
            return 4
        case "ldb":
            return 2
        case "ldw":
            return 6
        case "lea":
            return 14
        case "not":
            return 9
        case "xor":
            return 9
        case "lshf":
            return 13
        case "rshfl":
            return 13
        case "rshfa":
            return 13
        case "stb":
            return 3
        case "stw":
            return 7
        case "trap":
            return 15
    return 0

def isReg(r):
    return r in {"r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7"}

def isNum(n):
    return n.startswith("x") or n.startswith("#")

def isEmpty(a):
    return a == ""

# low l bits set, for truncating an immediate to its field width
def mask(l):
    return (1 << l) - 1

# the n/z/p condition bits live in instruction[11:9], one bit each
def brSelect(br):
    match br:
        case "brp":
            return 1
        case "brz":
            return 2
        case "brzp":
            return 3
        case "brn":
            return 4
        case "brnp":
            return 5
        case "brnz":
            return 6
        case "br":
            return 7
        case "brnzp":
            return 7
        case _:
            return 0

def registerDecode(reg):
    return int(reg[1])

# pass one: walk the program tracking the address of each line and record
# where every label lands. nothing is encoded yet, because a forward branch
# cannot be resolved until its target address is known.
def firstPass(lines):
    currAdd = 0
    for line in lines:
        res = parse_line(line)
        if (res != None):
            label, opc, arg1, arg2, arg3, arg4 = res
            if(opc != ".end"):
                if opc == ".orig":
                    currAdd = to_num(arg1)
                else: 
                    if (label != ""):
                        label_table[label] = currAdd
                    currAdd += 2
            else:
                break

# pass two: encode each line into a 16-bit word, now that label_table can
# resolve any symbol the first pass found
def secondPass(lines, f):
    currAdd = 0
    for line in lines:
        res = parse_line(line)
        if res != None:
            label, opc, arg1, arg2, arg3, arg4 = res
            opc_default = -1
            if opc == ".orig":
                currAdd = to_num(arg1)
                f.write(f"@{currAdd >> 1:04X}\n")
                continue
            elif(opc == ".end"):
                break
            elif(opc == ".fill"):
                if(isNum(arg1)):
                    f.write(f"{to_num(arg1):04X}\n") 
                else:
                    f.write(f"{label_table[arg1]:04X}\n") 
            # instructions with no operands are fixed encodings, so they are
            # emitted directly rather than assembled field by field
            elif(opc == "ret"):
                f.write(f"{0xC1C0:04X}\n") 
            elif(opc == "rti"):
                f.write(f"{0x8000:04X}\n") 
            elif(opc == "halt"):
                f.write(f"{0xF025:04X}\n") 
            elif(opc == "nop"):
                f.write(f"{0x0000:04X}\n") 
            else:
                op_num = opcode(opc)
                dr = 0
                sr = 0
                sr2 = 0
                imm = 0
                immLength = 0
                if isReg(arg1):
                    if op_num == 12 or op_num == 4:
                        sr = registerDecode(arg1)
                    else:
                        dr = registerDecode(arg1)
                else:
                    if isNum(arg1):
                        imm = to_num(arg1)
                        if op_num == 15:
                            immLength = 8
                        else:
                            immLength = 9
                    else:
                        # PC-relative offset. the machine adds to the INCREMENTED
                        # PC (currAdd + 2), and offsets count words not bytes
                        imm = (label_table[arg1] - currAdd - 2) // 2
                        if op_num == 0:
                            immLength = 9
                        else:
                            immLength = 11

                if(isEmpty(arg2)):
                    if(isReg(arg1)):
                        f.write(f"{(((op_num & 0xF) << 12) | (sr << 6)):04X}\n")
                    else:
                        imm = (imm) & mask(immLength)
                        branch = brSelect(opc)
                        jsr = 0
                        if(op_num == 4):
                            jsr = 1
                        f.write(f"{(((op_num & 0xF) << 12) | (branch << 9) | (jsr << 11) | imm):04X}\n")
                else:
                    if isReg(arg2):
                        sr = registerDecode(arg2)
                    else:
                        imm = (label_table[arg2] - currAdd - 2) // 2
                        immLength = 9
                    
                    if isEmpty(arg3):
                        ret = (((op_num & 0xF) << 12) | (dr << 9))
                        if isReg(arg2):
                            f.write(f"{(ret | (sr << 6) | 0x3F):04X}\n") 
                        else:
                            imm = (imm) & mask(immLength)
                            f.write(f"{(ret | imm):04X}\n") 
                    elif isReg(arg3):
                        sr2 = registerDecode(arg3)
                        f.write(f"{((op_num << 12) | (dr << 9) | (sr << 6) | sr2):04X}\n") 
                    else:
                        base = ((op_num << 12) | (dr << 9) | (sr << 6))
                        # SHF picks its direction and fill from bits [5:4]
                        if op_num == 13:
                            shift = 0
                            if opc == "rshfl":
                                shift = 1
                            elif opc == "rshfa":
                                shift = 3
                            immLength = 4
                            imm = (to_num(arg3) & mask(immLength))
                            f.write(f"{(base | (shift << 4) | imm):04X}\n") 
                        # ADD / AND / XOR set bit 5 to mark the imm5 form
                        elif op_num == 1 or op_num == 5 or op_num == 9:
                            immLength = 5
                            imm = (to_num(arg3)) & mask(immLength)
                            f.write(f"{(base | (1 << 5) | imm):04X}\n") 
                        else:
                            immLength = 6
                            imm = (to_num(arg3) & mask(immLength))
                            f.write(f"{base | imm:04X}\n") 
            currAdd += 2   # every LC-3b instruction is two bytes

def main():
    filename = sys.argv[1]
    with open(filename, "r") as f:
        lines = f.readlines()
    label_table.clear()
    firstPass(lines)
    with open("output.hex", "w") as f:
        secondPass(lines, f)  # pass the handle in

if __name__ == "__main__":
    main()