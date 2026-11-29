/* Compile against the upstream public header. No runtime adapter calls. */
#include <stddef.h>
#include <stdint.h>
#include <mongoose/j2534.h>
_Static_assert(sizeof(uint32_t) == 4, "32-bit scalar required");
_Static_assert(sizeof(PASSTHRU_MSG) == 4152, "Unexpected message ABI");
_Static_assert(offsetof(PASSTHRU_MSG, Data) == 24, "Unexpected data offset");
_Static_assert(offsetof(PASSTHRU_MSG, ExtraDataIndex) == 20, "Unexpected field offset");
_Static_assert(sizeof(SCONFIG) == 8, "Unexpected SCONFIG ABI");
_Static_assert(offsetof(SCONFIG_LIST, ConfigPtr) == 8, "Unexpected native x86_64 pointer offset");
_Static_assert(sizeof(SCONFIG_LIST) == 16, "Unexpected native x86_64 list ABI");
_Static_assert(offsetof(SBYTE_ARRAY, BytePtr) == 8, "Unexpected byte array pointer offset");
_Static_assert(sizeof(SBYTE_ARRAY) == 16, "Unexpected byte array ABI");
int main(void) { return 0; }
