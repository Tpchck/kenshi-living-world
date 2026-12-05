// KMM_Native 2.6: native snapshot record (see snapread.cpp). Plain C types only cross between the translation units.
#pragma once

struct KmmSnapRec
{
    double x, z;
    int player;      // 1: player character (the record is skipped, other fields stay empty)
    int dead;
    int has_fid;
    char fid[128];   // faction GameData stringID
    char pkey[128];  // Platoon::getPlatoonStringID, "" when the character has no platoon
};

// 0 ok, -1 fault (access violation or C++ exception inside the engine calls)
int Kmm_SnapRead(void* ch, KmmSnapRec* o);
