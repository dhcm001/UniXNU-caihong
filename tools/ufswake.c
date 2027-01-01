/* SPDX-License-Identifier: LicenseRef-MITNC-1.1
 * Rights-Reserved: TDM reserved under EU 2019/790 Art. 4(3), subject to LICENSE
 */
/* ufswake v10: final [[driver]] FV payload for caihong.
 * Maps the UFS host controller 0x1d84000 UC, sends one UIC DME_HIBERNATE_EXIT
 * (0x18) and returns. Verified in v9: HB=0 (success), HCS=0x10F, IS=0x400,
 * MAPRC=0. No selftest ring, no SMMU writes, no halt: the kernel's NativeUfs
 * configures its own SMMU bypass and rings its own NOP OUT doorbell.
 */
typedef unsigned long long u64;
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;

typedef struct { u32 d1; u16 d2; u16 d3; u8 d4[8]; } GUID;

typedef struct {
  u64 Hdr[3];
  void *RaiseTPL, *RestoreTPL, *AllocatePages, *FreePages, *GetMemoryMap, *AllocatePool, *FreePool;
  void *CreateEvent, *SetTimer, *WaitForEvent, *SignalEvent, *CloseEvent, *CheckEvent;
  void *InstallProtocolInterface, *ReinstallProtocolInterface, *UninstallProtocolInterface, *HandleProtocol, *Reserved;
  void *RegisterProtocolNotify, *LocateHandle, *LocateDevicePath, *InstallConfigurationTable, *LoadImage, *StartImage, *Exit;
  void *UnloadImage, *ExitBootServices, *GetNextMonotonicCount, *Stall;
  void *SetWatchdogTimer, *ConnectController, *DisconnectController, *OpenProtocol, *CloseProtocol;
  void *OpenProtocolInformation, *ProtocolsPerHandle, *LocateHandleBuffer;
  u64 (*LocateProtocol)(GUID *Protocol, void *Registration, void **Interface);
} EFI_BOOT_SERVICES;

typedef struct {
  u64 Hdr[3];
  void *FirmwareVendor; u32 FirmwareRevision; u32 pad;
  void *ConsoleInHandle; void *ConIn; void *ConsoleOutHandle; void *ConOut;
  void *StandardErrorHandle; void *StdErr; void *RuntimeServices; EFI_BOOT_SERVICES *BootServices;
} EFI_SYSTEM_TABLE;

typedef struct { void *Reset; u64 (*OutputString)(void *This, u16 *String); } SIMPLE_TEXT_OUT;

typedef struct {
  void *FlushDataCache, *EnableInterrupt, *DisableInterrupt, *GetInterruptState, *Init;
  void *RegisterInterruptHandler, *GetTimerValue;
  u64 (*SetMemoryAttributes)(void *This, u64 BaseAddress, u64 Length, u64 Attributes);
} CPU_ARCH_PROTOCOL;

static GUID gCpuGuid = { 0x26baccb1, 0x6f42, 0x11d4, { 0xbc, 0xe7, 0x00, 0x80, 0xc7, 0x3c, 0x88, 0x81 } };
#define ERRBASE 0x8000000000000000ULL

static SIMPLE_TEXT_OUT *gcon;
static u16 wbuf[512];
static u32 wlen;
static void wreset(void) { wlen = 0; }
static void wch(char c) { if (wlen < 510) wbuf[wlen++] = (u16)(unsigned char)c; }
static void wstr(const char *s) { while (*s) wch(*s++); }
static void whex(u32 v) { const char *h = "0123456789ABCDEF"; wstr("0X"); for (int i = 28; i >= 0; i -= 4) wch(h[(v >> i) & 15]); }
static void wdec(u32 v) { char t[12]; int n = 0; if (!v) { wch('0'); return; } while (v) { t[n++] = (char)('0' + v % 10); v /= 10; } while (n) wch(t[--n]); }
static void wnl(void) { wch('\r'); wch('\n'); }
static void wflush(void) { if (!gcon) return; wbuf[wlen] = 0; gcon->OutputString(gcon, wbuf); wlen = 0; }

static volatile unsigned char *hc;
static u32 rd(u32 off) { return *(volatile u32 *)(hc + off); }
static void wr(u32 off, u32 v) { *(volatile u32 *)(hc + off) = v; __asm__ volatile("dsb sy" ::: "memory"); }

static u32 hibexit(void)
{
  u32 spin, code;
  wr(0x20, 0xffffffffu);
  wr(0x94, 0);
  wr(0x98, 0);
  wr(0x9c, 0);
  wr(0x90, 0x18);
  for (spin = 0; spin < 2000000; spin++) {
    u32 v = rd(0x20);
    if (v & ((1u << 10) | (1u << 8) | (1u << 6) | (1u << 5))) break;
  }
  if (spin >= 2000000) { wr(0x20, 0xffffffffu); return 0xff; }
  code = rd(0x98) & 0xff;
  wr(0x20, 0xffffffffu);
  return code;
}

u64 EfiMain(void *ImageHandle, EFI_SYSTEM_TABLE *ST)
{
  EFI_BOOT_SERVICES *bs;
  void *cpu = 0;
  CPU_ARCH_PROTOCOL *cp = 0;
  u32 spin, rc = 0, hb = 0xffffffffu, hcs0 = 0, is0 = 0;
  (void)ImageHandle;
  if (!ST || !ST->BootServices) return 1;
  bs = ST->BootServices;
  gcon = (SIMPLE_TEXT_OUT *)ST->ConOut;
  wreset(); wstr("UFSWAKE-V10 START"); wnl(); wflush();

  if (bs->LocateProtocol(&gCpuGuid, 0, &cpu) || !cpu) rc = 2;
  else {
    cp = (CPU_ARCH_PROTOCOL *)cpu;
    if (cp->SetMemoryAttributes(cpu, 0x1d84000ULL, 0x3000ULL, 0x1ULL)) rc = 3;
  }
  if (!rc) {
    hc = (volatile unsigned char *)0x1d84000ULL;
    hcs0 = rd(0x30); is0 = rd(0x20);
    for (spin = 0; spin < 2000000 && !(rd(0x30) & 8); spin++) { }
    if (!(rd(0x30) & 8)) rc = 4;
  }
  if (!rc) {
    hb = hibexit();
    if (hb == 0xff) rc = 5;
    else if (hb) rc = 0x10 | hb;
  }
  wreset();
  wstr("UFSWAKE-V10 HCS "); whex(hcs0); wstr(" IS "); whex(is0); wstr(" HB "); whex(hb);
  wstr(" RC "); wdec(rc); wnl();
  wflush();
  if (rc) return ERRBASE | rc;
  return 0;
}
