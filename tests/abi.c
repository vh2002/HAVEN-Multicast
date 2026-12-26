/* SPDX-License-Identifier: MIT
 * Compare Python's wire inputs against the local Linux userspace headers. */
#include <stddef.h>
#include <linux/mroute.h>

#define CHECK(expr) _Static_assert((expr), #expr)
CHECK(MRT_INIT == 200 && MRT_DONE == 201 && MRT_ADD_VIF == 202 && MRT_ADD_MFC == 204);
CHECK(MAXVIFS == 32 && VIFF_USE_IFINDEX == 8);
CHECK(sizeof(struct vifctl) == 16);
CHECK(offsetof(struct vifctl, vifc_lcl_ifindex) == 8);
CHECK(offsetof(struct vifctl, vifc_rmt_addr) == 12);
CHECK(sizeof(struct mfcctl) == 60);
CHECK(offsetof(struct mfcctl, mfcc_mcastgrp) == 4);
CHECK(offsetof(struct mfcctl, mfcc_parent) == 8);
CHECK(offsetof(struct mfcctl, mfcc_ttls) == 10);
CHECK(offsetof(struct mfcctl, mfcc_pkt_cnt) == 44);
CHECK(offsetof(struct mfcctl, mfcc_expire) == 56);
