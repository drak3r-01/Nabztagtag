/* For the PC harness: the real header, minus the writes to the USB controller. */
#include_next "usb/hcd.h"
#undef disable_ohci_irq
#undef enable_ohci_irq
#define disable_ohci_irq()
#define enable_ohci_irq()
