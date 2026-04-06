CC = gcc
OBJCOPY =
OBJDUMP =
SIZE =
AR =
NM =
HEX =
EEP =
BIN =

COMPILEFLAGS += -funsigned-char
COMPILEFLAGS += -ffunction-sections
COMPILEFLAGS += -fdata-sections
COMPILEFLAGS += -fshort-enums
COMPILEFLAGS += -DPLATFORM_LINUX

CFLAGS += $(COMPILEFLAGS)
CFLAGS += -fno-strict-aliasing
CFLAGS += -Wno-int-to-pointer-cast
CFLAGS += -Wno-pointer-to-int-cast

CXXFLAGS += $(COMPILEFLAGS)
CXXFLAGS += -fno-exceptions

LDFLAGS += -lpthread
