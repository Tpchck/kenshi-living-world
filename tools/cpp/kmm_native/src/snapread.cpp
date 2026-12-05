// KMM_Native 2.6 — native read of one NPC snapshot record for KMM_Gov.snapshot (FPS 2026-11-18).
// Lua used ~9 calls per character (isPlayerCharacter, getPosition, isDead, getFaction, getData, stringID, getPlatoon, .me,
// getPlatoonStringID), each with a userdata or a string. One call here returns the same scalars.
// Full KenshiLib headers (like salvage.cpp): layouts come from the headers, methods are KenshiLib exports, no hand offsets.
// Every engine access sits under SEH in SnapReadSeh; the C++ part with std::string lives in SnapReadInner.
// KMM_Gov checks the first records against its own Lua path and switches the native path off on any mismatch.
#define _CRT_SECURE_NO_WARNINGS
#pragma warning(push, 0)
#pragma warning(disable: 4251 4275 4482 4800 4996)
#include <kenshi/GameData.h>
#include <kenshi/RootObject.h>
#include <kenshi/Character.h>
#include <kenshi/Faction.h>
#include <kenshi/Platoon.h>
#include <ogre/OgreVector3.h>
#pragma warning(pop)
#include <string.h>
#include "snapread.h"

static void CopyStr(char* dst, size_t cap, const std::string& s)
{
    size_t n = s.size();
    if (n >= cap) n = cap - 1;
    memcpy(dst, s.data(), n);
    dst[n] = 0;
}

static void SnapReadInner(Character* c, KmmSnapRec* o)
{
    o->player = c->isPlayerCharacter() ? 1 : 0;
    if (o->player) return;
    Ogre::Vector3 p = c->getPosition();
    o->x = p.x;
    o->z = p.z;
    o->dead = c->isDead() ? 1 : 0;
    Faction* f = c->getFaction();
    GameData* gd = f ? f->data : NULL;
    if (gd) { CopyStr(o->fid, sizeof(o->fid), gd->stringID); o->has_fid = 1; }
    ActivePlatoon* ap = c->getPlatoon();
    Platoon* me = ap ? ap->me : NULL;
    if (me) CopyStr(o->pkey, sizeof(o->pkey), me->getPlatoonStringID());
}

// no C++ objects here (SEH)
static int SnapReadSeh(Character* c, KmmSnapRec* o)
{
    __try { SnapReadInner(c, o); return 0; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

int Kmm_SnapRead(void* ch, KmmSnapRec* o)
{
    memset(o, 0, sizeof(*o));
    if (!ch) return -1;
    try { return SnapReadSeh((Character*)ch, o); }
    catch (...) { return -1; }
}
