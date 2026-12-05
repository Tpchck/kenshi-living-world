// KMM_Native v2.4 (NATIVE2: + read-only faction_force; + tooltip compaction; + P4 LongTerm memory; + 2.4 salvage/butcher menu, salvage.cpp) - RE_Kenshi plugin.
//  * hooks WorldEventStateQuery::isTrue (via KenshiLib::AddHook) and applies per-stringID overrides set from Lua;
//  * exposes the Lua module "kmm_native" through the KenshiLua C++ Extension SDK.
// Rules: no exception crosses the DLL boundary, any init failure is logged and the plugin stays inert,
// the hook never touches Lua, the Lua functions only run on the Lua thread (they are called by Lua itself).
#define WIN32_LEAN_AND_MEAN
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <stddef.h>
#include <string.h>
#include <string>
#include <vector>
#include <unordered_map>

#include "kenshi_decl.h"
#include "KenshiLua.h"
#include "tooltip_compact.h"
#include "salvage.h"
#include "snapread.h"
#include <tlhelp32.h>

#define KMM_VERSION "2.13.1"
#define KMM_EXPECTED_GAME_VERSION "1.0.65"
#define GAMEDATA_STRINGID_OFFSET 0x58   // GameData::stringID (kenshi/GameData.h, std::string, VC10 x64 layout)
#define SID_MAX 255

// ---------------------------------------------------------------- logging
static void Log(const char* msg, bool isError)
{
    try
    {
        std::string s("KMM_Native: ");
        s += msg;
        if (isError) ErrorLog(s.c_str()); else DebugLog(s.c_str());
    }
    catch (...) {}
}
static void Logf(bool isError, const char* fmt, ...)
{
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    _vsnprintf_s(buf, sizeof(buf), _TRUNCATE, fmt, ap);
    va_end(ap);
    Log(buf, isError);
}
// salvage.cpp logs through here (salvage.h)
void KmmLog(bool isError, const char* fmt, ...)
{
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    _vsnprintf_s(buf, sizeof(buf), _TRUNCATE, fmt, ap);
    va_end(ap);
    Log(buf, isError);
}

// Hooks that can run off the main thread (Tasker::score, bed scores) never call the log: they format into a small ring
// (lock-free: a slot is taken by an interlocked counter, published by its ready flag) and the main loop flushes it from Kmm_FrameBeat.
struct HookLogSlot { volatile LONG ready; char text[256]; };
static HookLogSlot g_hlRing[16];
static volatile LONG g_hlCount = 0;
static void HookLogf(const char* fmt, ...)
{
    LONG i = (InterlockedIncrement(&g_hlCount) - 1) & 15;
    HookLogSlot& sl = g_hlRing[i];
    if (sl.ready) return;                                   // a full ring drops the line (the lines are few)
    va_list ap;
    va_start(ap, fmt);
    _vsnprintf_s(sl.text, sizeof(sl.text), _TRUNCATE, fmt, ap);
    va_end(ap);
    InterlockedExchange(&sl.ready, 1);
}
static void HookLogFlush()
{
    for (int i = 0; i < 16; ++i)
        if (g_hlRing[i].ready) { Log(g_hlRing[i].text, false); InterlockedExchange(&g_hlRing[i].ready, 0); }
}

// ---------------------------------------------------------------- state
namespace
{
    struct Tables
    {
        SRWLOCK lock;
        std::unordered_map<const void*, int> queryToId;   // WorldEventStateQuery* -> sid id
        std::unordered_map<std::string, int> sidToId;
        std::vector<signed char> ov;                      // per sid id: -1 none, 0 false, 1 true
    };

    Tables* g_t = NULL;                  // allocated once, never freed (no destructor order problems at exit)
    volatile LONG g_active = 0;          // number of active overrides; 0 -> hot path returns immediately
    volatile LONG g_hookInstalled = 0;   // isTrue hook installed
    volatile LONG g_getHookInstalled = 0;
    volatile LONG g_nHits = 0;           // overrides applied
    volatile LONG g_nUnmapped = 0;       // isTrue calls on queries we have no sid for (while overrides active)
    volatile LONG g_nMapped = 0;
    bool g_enabled = false;
    bool g_wsHook = false;
    bool g_luaRegistered = false;
    bool g_forceRead = false;            // NATIVE2: faction_force enabled (config + gates passed)
    bool g_memory = false;               // P4: remember_lt / memory_lt enabled (config "native_memory", default true, + version gate)
    volatile LONG g_nRemembered = 0;     // LongTerm tags written
    volatile LONG g_memLoggedFirst = 0;

    bool (*g_isTrueOrig)(const void*) = NULL;
    void* (*g_getFromDataOrig)(void*) = NULL;

    struct SharedLock
    {
        explicit SharedLock(SRWLOCK* l) : l_(l) { AcquireSRWLockShared(l_); }
        ~SharedLock() { ReleaseSRWLockShared(l_); }
        SRWLOCK* l_;
    private:
        SharedLock(const SharedLock&); SharedLock& operator=(const SharedLock&);
    };
    struct ExclusiveLock
    {
        explicit ExclusiveLock(SRWLOCK* l) : l_(l) { AcquireSRWLockExclusive(l_); }
        ~ExclusiveLock() { ReleaseSRWLockExclusive(l_); }
        SRWLOCK* l_;
    private:
        ExclusiveLock(const ExclusiveLock&); ExclusiveLock& operator=(const ExclusiveLock&);
    };

    // id for a sid, creating it if needed. Caller holds the exclusive lock.
    int InternLocked(const std::string& sid)
    {
        std::unordered_map<std::string, int>::iterator it = g_t->sidToId.find(sid);
        if (it != g_t->sidToId.end()) return it->second;
        int id = (int)g_t->ov.size();
        g_t->ov.push_back(-1);
        g_t->sidToId.insert(std::make_pair(sid, id));
        return id;
    }
}

// ---------------------------------------------------------------- reading GameData::stringID safely
// std::string, VC10 x64: char buf[16] | char* ptr; size_t size (+16); size_t reserve (+24). Uses SEH, so no C++ objects here.
static bool ReadSid(const void* gd, char* out, size_t cap)
{
    __try
    {
        const char* base = (const char*)gd + GAMEDATA_STRINGID_OFFSET;
        size_t size = *(const size_t*)(base + 16);
        size_t res = *(const size_t*)(base + 24);
        if (res < 15 || size == 0 || size > res || size >= cap) return false;
        const char* p = (res >= 16) ? *(const char* const*)base : base;
        for (size_t i = 0; i < size; ++i)
        {
            unsigned char c = (unsigned char)p[i];
            if (c < 0x20) return false;
            out[i] = (char)c;
        }
        out[size] = 0;
        return true;
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        return false;
    }
}

// ---------------------------------------------------------------- hooks
static void* getFromData_hook(void* d)
{
    void* q = g_getFromDataOrig ? g_getFromDataOrig(d) : NULL;
    if (!q || !d || !g_t) return q;
    try
    {
        {
            SharedLock sl(&g_t->lock);
            if (g_t->queryToId.find(q) != g_t->queryToId.end()) return q;   // already mapped (one query per GameData)
        }
        char buf[SID_MAX + 1];
        if (!ReadSid(d, buf, sizeof(buf))) return q;
        std::string sid(buf);
        ExclusiveLock el(&g_t->lock);
        int id = InternLocked(sid);
        if (g_t->queryToId.insert(std::make_pair((const void*)q, id)).second)
            InterlockedIncrement(&g_nMapped);
    }
    catch (...) {}
    return q;
}

static bool isTrue_hook(const void* self)
{
    bool r = g_isTrueOrig ? g_isTrueOrig(self) : false;
    if (g_active == 0 || !g_t) return r;   // hot path: nothing to override
    try
    {
        SharedLock sl(&g_t->lock);
        std::unordered_map<const void*, int>::const_iterator it = g_t->queryToId.find(self);
        if (it == g_t->queryToId.end())
        {
            InterlockedIncrement(&g_nUnmapped);
            return r;
        }
        signed char v = g_t->ov[(size_t)it->second];
        if (v >= 0)
        {
            InterlockedIncrement(&g_nHits);
            return v != 0;
        }
    }
    catch (...) {}
    return r;
}


// ---------------------------------------------------------------- TOOLTIP: compaction of per-race lines (v2.2)
// Hooks InventoryItemBase/Sword/Crossbow::getTooltipData1 (the functions that emit "Damage vs <race> +N%" lines and the
// "-Only for:" race list; found by their string references in kenshi_x64.exe 1.0.65). We call the original, then post-process
// the std::vector<StringPair> it filled. The vector is never reallocated: only strings of EXISTING elements are overwritten,
// then the trailing elements are destroyed (their two std::strings) and the end pointer is moved back.
// Every layout assumption is checked at runtime; on any doubt or exception the lines stay as the game made them,
// and the feature is switched off for the rest of the session.
namespace
{
    struct SPView                       // StringPair (kenshi/util/StringPair.h): vtable, s1 @0x8, s2 @0x30, val1 @0x58
    {
        void* vt;
        std::string s1;
        std::string s2;
        float val1;
    };
    struct VecView { SPView* first; SPView* last; SPView* end; };   // VC10 x64 std::vector: _Myfirst, _Mylast, _Myend (empty allocator)
    typedef char chk_sp_size[(sizeof(SPView) == 0x60) ? 1 : -1];
    typedef char chk_sp_s1[(offsetof(SPView, s1) == 0x8) ? 1 : -1];
    typedef char chk_sp_s2[(offsetof(SPView, s2) == 0x30) ? 1 : -1];
    typedef char chk_sp_v1[(offsetof(SPView, val1) == 0x58) ? 1 : -1];
    typedef char chk_str_size[(sizeof(std::string) == 40) ? 1 : -1];

    volatile LONG g_ttOff = 0;          // set once something looks wrong
    volatile LONG g_ttHooks = 0;        // installed hooks
    volatile LONG g_ttCompacted = 0;    // tooltips changed
    volatile LONG g_ttLoggedFirst = 0;
    bool g_ttWanted = true;             // config "tooltip_compact"
    const unsigned char* g_exeBase = NULL;
    size_t g_exeSize = 0;

    void (*g_tipOrigSword)(void*, void*) = NULL;
    void (*g_tipOrigXbow)(void*, void*) = NULL;
    void (*g_tipOrigBase)(void*, void*) = NULL;

    bool StrOk(const std::string& s)
    {
        const size_t* f = (const size_t*)&s;     // buf[16] | ptr ; size @16 ; reserve @24
        size_t size = f[2], res = f[3];
        return res >= 15 && res < (1u << 20) && size <= res && (res < 16 || f[0] != 0);
    }
    bool InExe(const void* p)
    {
        return g_exeBase && p >= (const void*)g_exeBase && p < (const void*)(g_exeBase + g_exeSize);
    }

    // C++ objects live here, SEH lives in TipProcessSeh. Returns 1 changed, 0 untouched, -1 invalid layout / exception.
    int TipProcessInner(void* vecp)
    {
        try
        {
            VecView* v = (VecView*)vecp;
            if (!v->first || !v->last || !v->end) return 0;
            if (((uintptr_t)v->first & 7) || ((uintptr_t)v->last & 7) || ((uintptr_t)v->end & 7)) return -1;
            if (v->first > v->last || v->last > v->end) return -1;
            size_t bytes = (size_t)((const char*)v->last - (const char*)v->first);
            if (bytes % sizeof(SPView) != 0) return -1;
            size_t n = bytes / sizeof(SPView);
            if (n < (size_t)kmmtip::RUN_MIN) return 0;       // nothing to merge in short tooltips
            if (n > 2000) return -1;
            void* vt = v->first[0].vt;
            if (!InExe(vt)) return -1;                       // every StringPair vtable lives in the game executable
            std::vector<kmmtip::Line> in;
            in.reserve(n);
            for (size_t i = 0; i < n; ++i)
            {
                const SPView& e = v->first[i];
                if (e.vt != vt || !StrOk(e.s1) || !StrOk(e.s2)) return -1;
                uint32_t bits;
                memcpy(&bits, &e.val1, 4);
                in.push_back(kmmtip::Line(e.s1, e.s2, bits));
            }
            std::vector<kmmtip::Line> out;
            if (!kmmtip::Compact(in, out)) return 0;
            if (out.empty() || out.size() >= n) return 0;
            for (size_t i = 0; i < out.size(); ++i)          // overwrite existing elements (std::string assign, same CRT as the game)
            {
                SPView& e = v->first[i];
                e.s1 = out[i].s1;
                e.s2 = out[i].s2;
                memcpy(&e.val1, &out[i].vbits, 4);
            }
            for (size_t i = out.size(); i < n; ++i)          // destroy the surplus tail; StringPair owns nothing but the two strings
            {
                v->first[i].s1.~basic_string();
                v->first[i].s2.~basic_string();
            }
            v->last = v->first + out.size();
            return 1;
        }
        catch (...) { return -1; }
    }
    int TipProcessSeh(void* vecp)
    {
        __try { return TipProcessInner(vecp); }
        __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
    }
    void TipAfter(void* vecp)
    {
        if (g_ttOff || !vecp) return;
        int r = TipProcessSeh(vecp);
        if (r > 0)
        {
            InterlockedIncrement(&g_ttCompacted);
            if (InterlockedExchange(&g_ttLoggedFirst, 1) == 0) Log("tooltip compaction applied (first time)", false);
        }
        else if (r < 0)
        {
            if (InterlockedExchange(&g_ttOff, 1) == 0) Log("tooltip compaction: unexpected vector/string state or exception, feature disabled for this session", true);
        }
    }
    void tip_sword_hook(void* self, void* vec) { if (g_tipOrigSword) g_tipOrigSword(self, vec); TipAfter(vec); }
    void tip_xbow_hook(void* self, void* vec) { if (g_tipOrigXbow) g_tipOrigXbow(self, vec); TipAfter(vec); }
    void tip_base_hook(void* self, void* vec) { if (g_tipOrigBase) g_tipOrigBase(self, vec); TipAfter(vec); }
}

// ---------------------------------------------------------------- override table API (thread-safe)
static bool ws_set(const std::string& sid, bool value)
{
    if (!g_t || !g_hookInstalled || sid.empty() || sid.size() > SID_MAX) return false;
    try
    {
        ExclusiveLock el(&g_t->lock);
        int id = InternLocked(sid);
        if (g_t->ov[(size_t)id] < 0) InterlockedIncrement(&g_active);
        g_t->ov[(size_t)id] = value ? 1 : 0;
        return true;
    }
    catch (...) { return false; }
}

static bool ws_clear(const std::string& sid)
{
    if (!g_t) return false;
    try
    {
        ExclusiveLock el(&g_t->lock);
        std::unordered_map<std::string, int>::iterator it = g_t->sidToId.find(sid);
        if (it == g_t->sidToId.end() || g_t->ov[(size_t)it->second] < 0) return false;
        g_t->ov[(size_t)it->second] = -1;
        InterlockedDecrement(&g_active);
        return true;
    }
    catch (...) { return false; }
}

static int ws_clear_all()
{
    if (!g_t) return 0;
    try
    {
        ExclusiveLock el(&g_t->lock);
        int n = 0;
        for (size_t i = 0; i < g_t->ov.size(); ++i)
            if (g_t->ov[i] >= 0) { g_t->ov[i] = -1; ++n; }
        InterlockedExchange(&g_active, 0);
        return n;
    }
    catch (...) { return 0; }
}

// -1 none, 0 false, 1 true
static int ws_get(const std::string& sid)
{
    if (!g_t) return -1;
    try
    {
        SharedLock sl(&g_t->lock);
        std::unordered_map<std::string, int>::const_iterator it = g_t->sidToId.find(sid);
        return it == g_t->sidToId.end() ? -1 : (int)g_t->ov[(size_t)it->second];
    }
    catch (...) { return -1; }
}

// ---------------------------------------------------------------- Lua module (raw KenshiLua C ABI, runs on the Lua thread)
enum { LT_BOOLEAN = 1, LT_STRING = 4 };

static KenshiLua_ApiV1* Api() { return KenshiLua::Detail::GetApi(); }

// returns false if argument idx is not a string
static bool ArgString(KenshiLua_ApiV1* a, lua_State* L, int idx, std::string& out)
{
    if (a->type(L, idx) != LT_STRING) return false;
    size_t len = 0;
    const char* s = a->toLString(L, idx, &len);
    if (!s) return false;
    out.assign(s, len);
    return true;
}

static int L_ws_set(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        std::string sid;
        bool ok = ArgString(a, L, 1, sid) && a->type(L, 2) == LT_BOOLEAN && ws_set(sid, a->toBoolean(L, 2) != 0);
        a->pushBoolean(L, ok ? 1 : 0);
    }
    catch (...) { a->pushBoolean(L, 0); }
    return 1;
}

static int L_ws_clear(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        std::string sid;
        a->pushBoolean(L, (ArgString(a, L, 1, sid) && ws_clear(sid)) ? 1 : 0);
    }
    catch (...) { a->pushBoolean(L, 0); }
    return 1;
}

static int L_ws_clear_all(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    a->pushInteger(L, (ptrdiff_t)ws_clear_all());
    return 1;
}

static int L_ws_get(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        std::string sid;
        int v = ArgString(a, L, 1, sid) ? ws_get(sid) : -1;
        if (v < 0) a->pushNil(L); else a->pushBoolean(L, v);
    }
    catch (...) { a->pushNil(L); }
    return 1;
}

static int L_ws_hook_active(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    a->pushBoolean(L, g_hookInstalled ? 1 : 0);
    return 1;
}

static void SetNum(KenshiLua_ApiV1* a, lua_State* L, const char* key, double v)
{
    a->pushNumber(L, v);
    a->setField(L, -2, key);
}

static int L_ws_stats(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    a->newTable(L);
    SetNum(a, L, "hooked", g_hookInstalled ? 1 : 0);
    SetNum(a, L, "get_hook", g_getHookInstalled ? 1 : 0);
    SetNum(a, L, "queries_mapped", (double)g_nMapped);
    SetNum(a, L, "overrides", (double)g_active);
    SetNum(a, L, "hits", (double)g_nHits);
    SetNum(a, L, "unmapped_calls", (double)g_nUnmapped);
    SetNum(a, L, "tooltip_hooks", (double)g_ttHooks);
    SetNum(a, L, "tooltip_compacted", (double)g_ttCompacted);
    SetNum(a, L, "tooltip_off", (double)g_ttOff);
    SetNum(a, L, "memory", g_memory ? 1 : 0);
    SetNum(a, L, "remembered", (double)g_nRemembered);
    return 1;
}

// ---------------------------------------------------------------- NATIVE2: faction force (read only, SEH)
struct ForceResult
{
    int ok;                       // 1 = faction found and lists read
    int activeSquads, activeChars, unloadedSquads, unloadedChars, deadSquads, imprisonedSquads;
};

// lektor<Platoon*> at faction+off -> sums platoon data. No C++ objects (SEH). Returns false on any fault or implausible data.
static bool ReadPlatoonList(const char* faction, size_t off, int* squads, int* chars, int* dead, int* prison)
{
    __try
    {
        const char* lk = faction + off;
        unsigned int count = *(const unsigned int*)(lk + KMM_LEKTOR_COUNT_OFF);
        const char* const* stuff = *(const char* const* const*)(lk + KMM_LEKTOR_STUFF_OFF);
        if (count == 0) return true;
        if (count > 20000 || !stuff) return false;
        for (unsigned int i = 0; i < count; ++i)
        {
            const char* p = stuff[i];
            if (!p || ((uintptr_t)p & 7) != 0) continue;
            bool isDead = *(const unsigned char*)(p + KMM_PLT_ISDEAD_OFF) != 0;
            bool isPrison = *(const unsigned char*)(p + KMM_PLT_IMPRISONED_OFF) != 0;
            int n = *(const int*)(p + KMM_PLT_CHARCOUNT_OFF);
            if (isDead) { ++*dead; continue; }
            if (isPrison) ++*prison;
            if (n < 0 || n > 1000) n = 0;
            ++*squads;
            *chars += n;
        }
        return true;
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        return false;
    }
}

static Faction* FindFactionSeh(const std::string& sid)
{
    __try
    {
        if (!ou) return NULL;
        FactionManager* fm = *(FactionManager* const*)((const char*)ou + KMM_GW_FACTIONMGR_OFF);
        if (!fm) return NULL;
        return fm->getFactionByStringID(sid);
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        return NULL;
    }
}

static bool FactionForce(const std::string& sid, ForceResult& r)
{
    memset(&r, 0, sizeof(r));
    if (!g_forceRead || sid.empty() || sid.size() > SID_MAX) return false;
    Faction* f = FindFactionSeh(sid);
    if (!f) return false;
    const char* fc = (const char*)f;
    int dead = 0, prison = 0;
    if (!ReadPlatoonList(fc, KMM_FAC_ACTIVE_OFF, &r.activeSquads, &r.activeChars, &dead, &prison)) return false;
    if (!ReadPlatoonList(fc, KMM_FAC_UNLOADED_OFF, &r.unloadedSquads, &r.unloadedChars, &dead, &prison)) return false;
    r.deadSquads = dead;
    r.imprisonedSquads = prison;
    r.ok = 1;
    return true;
}

static int L_faction_force(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        std::string sid;
        ForceResult r;
        if (!ArgString(a, L, 1, sid) || !FactionForce(sid, r)) { a->pushNil(L); return 1; }
        a->newTable(L);
        SetNum(a, L, "squads", r.activeSquads + r.unloadedSquads);
        SetNum(a, L, "chars", r.activeChars + r.unloadedChars);
        SetNum(a, L, "active_squads", r.activeSquads);
        SetNum(a, L, "active_chars", r.activeChars);
        SetNum(a, L, "unloaded_squads", r.unloadedSquads);
        SetNum(a, L, "unloaded_chars", r.unloadedChars);
        SetNum(a, L, "dead_squads", r.deadSquads);
        SetNum(a, L, "imprisoned_squads", r.imprisonedSquads);
    }
    catch (...) { a->pushNil(L); }
    return 1;
}

// ---------------------------------------------------------------- P4 (B2): long-term memory (Character::rememberCharacter LT, RVA 0x6732A0)
// Lua passes Character userdata; the pointer is taken with testObject (never raises a Lua error) under the metatables a
// character can carry. CharacterHuman/CharacterAnimal derive only from Character (single inheritance) -> same pointer.
static const char* const CHAR_MT[] = { "KenshiLua.Character", "KenshiLua.CharacterHuman", "KenshiLua.CharacterAnimal" };

static Character* ArgCharacter(KenshiLua_ApiV1* a, lua_State* L, int idx)
{
    if (!a->testObject) return NULL;
    for (size_t i = 0; i < sizeof(CHAR_MT) / sizeof(CHAR_MT[0]); ++i)
    {
        void* p = a->testObject(L, idx, CHAR_MT[i]);
        if (p && ((uintptr_t)p & 7) == 0) return (Character*)p;
    }
    return NULL;
}

// no C++ objects here (SEH)
static bool RememberLtSeh(Character* self, Character* who, int tag)
{
    __try { self->rememberCharacter(who, (CharacterPerceptionTags_LongTerm)tag); return true; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static int MemoryLtSeh(Character* self, Character* who, int tag)   // 1 / 0, -1 fault
{
    __try { return self->getCharacterMemoryTag(who, (CharacterPerceptionTags_LongTerm)tag) ? 1 : 0; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

// common argument check: (npc, who, tag 1..LT_MAX-1). Returns NULL reason on success.
static const char* MemoryArgs(KenshiLua_ApiV1* a, lua_State* L, Character** self, Character** who, int* tag)
{
    if (!g_memory) return "disabled";
    *self = ArgCharacter(a, L, 1);
    *who = ArgCharacter(a, L, 2);
    if (!*self || !*who) return "not a character";
    if (*self == *who) return "same character";
    if (a->type(L, 3) != 3 /* LUA_TNUMBER */) return "tag not a number";
    double t = a->toNumber(L, 3);
    if (!(t >= (double)LT_MY_INTRUDER && t < (double)LT_MAX) || t != (double)(int)t) return "tag out of range";
    *tag = (int)t;
    return NULL;
}

// kmm_native.remember_lt(npc, who, tag) -> true | false, reason
static int L_remember_lt(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        Character* self = NULL; Character* who = NULL; int tag = 0;
        const char* why = MemoryArgs(a, L, &self, &who, &tag);
        if (!why && !RememberLtSeh(self, who, tag))
        {
            why = "fault";
            g_memory = false;   // an access violation means our assumptions are wrong: no more writes this session
            Log("remember_lt: access violation in rememberCharacter(LT), native memory disabled for this session", true);
        }
        if (!why)
        {
            InterlockedIncrement(&g_nRemembered);
            if (InterlockedExchange(&g_memLoggedFirst, 1) == 0) Logf(false, "remember_lt: first LongTerm tag %d written", tag);
            a->pushBoolean(L, 1);
            return 1;
        }
        a->pushBoolean(L, 0);
        a->pushString(L, why);
        return 2;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}

// kmm_native.memory_lt(npc, who, tag) -> true | false | nil, reason
static int L_memory_lt(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        Character* self = NULL; Character* who = NULL; int tag = 0;
        const char* why = MemoryArgs(a, L, &self, &who, &tag);
        int r = why ? -1 : MemoryLtSeh(self, who, tag);
        if (r >= 0) { a->pushBoolean(L, r); return 1; }
        a->pushNil(L);
        a->pushString(L, why ? why : "fault");
        return 2;
    }
    catch (...) { a->pushNil(L); return 1; }
}

// ---------------------------------------------------------------- 2.6 (FPS 2026-11-18): one snapshot record per call (snapread.cpp)
// kmm_native.snap_read(ch) -> false                      (player character, not a snapshot record)
//                          -> x, z, dead, fid|nil, pkey  (pkey "" without platoon)
//                          -> nil, reason                (not a character / fault)
static volatile LONG g_snapFaults = 0;
static int L_snap_read(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        Character* ch = ArgCharacter(a, L, 1);
        if (!ch) { a->pushNil(L); a->pushString(L, "not a character"); return 2; }
        KmmSnapRec r;
        if (Kmm_SnapRead(ch, &r) != 0)
        {
            if (InterlockedIncrement(&g_snapFaults) == 1) Log("snap_read: fault reading a character (Lua path keeps the snapshot)", true);
            a->pushNil(L); a->pushString(L, "fault"); return 2;
        }
        if (r.player) { a->pushBoolean(L, 0); return 1; }
        a->pushNumber(L, r.x);
        a->pushNumber(L, r.z);
        a->pushBoolean(L, r.dead);
        if (r.has_fid) a->pushString(L, r.fid); else a->pushNil(L);
        a->pushString(L, r.pkey);
        return 5;
    }
    catch (...) { a->pushNil(L); a->pushString(L, "exception"); return 2; }
}

static int L_version(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    a->pushString(L, KMM_VERSION);
    return 1;
}

// Ð¡Ð¼Ð¾ÑƒÐº-Ñ‚ÐµÑÑ‚ (tools\smoke.py --world): Ð·Ð°Ð³Ñ€ÑƒÐ·Ð¸Ñ‚ÑŒ Ñ‚ÐµÑÑ‚Ð¾Ð²Ñ‹Ð¹ ÑÐµÐ¹Ð² Ð¸Ð· Ð³Ð»Ð°Ð²Ð½Ð¾Ð³Ð¾ Ð¼ÐµÐ½ÑŽ.
// Ð”Ð²Ð¾Ð¹Ð½Ð¾Ð¹ Ð·Ð°Ð¼Ð¾Ðº: Ñ€Ð°Ð±Ð¾Ñ‚Ð°ÐµÑ‚, Ñ‚Ð¾Ð»ÑŒÐºÐ¾ ÐµÑÐ»Ð¸ smoke.py Ð¿Ð¾Ð»Ð¾Ð¶Ð¸Ð» Ñ„Ð»Ð°Ð³-Ñ„Ð°Ð¹Ð»; Ð¸Ð½Ð°Ñ‡Ðµ Ð½Ð¸Ñ‡ÐµÐ³Ð¾ Ð½Ðµ Ð´ÐµÐ»Ð°ÐµÑ‚ (Ð² Ð¾Ð±Ñ‹Ñ‡Ð½Ð¾Ð¹ Ð¸Ð³Ñ€Ðµ Ð½Ðµ ÑÑ€Ð°Ð±Ð°Ñ‚Ñ‹Ð²Ð°ÐµÑ‚).
static int L_smoke_load(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    bool ok = false;
    try
    {
        std::string name;
        if (ArgString(a, L, 1, name) && !name.empty()
            && GetFileAttributesA("C:/KenshiModMap/logs/smoke_load.txt") != INVALID_FILE_ATTRIBUTES)
        {
            SaveManager* sm = SaveManager::getSingleton();
            if (sm) { Logf(false, "smoke: loading save '%s'", name.c_str()); sm->load(name); ok = true; }
        }
    }
    catch (...) { ok = false; }
    a->pushBoolean(L, ok ? 1 : 0);
    return 1;
}

// ---------------------------------------------------------------- HANG WATCHDOG (v2.5, playtest 2026-11-17)
// A new game froze seconds after the world appeared, with no error and no dump. Lua calls kmm_native.beat() from every
// runtime tick (main thread). A background thread checks the last beat once a second; when the main thread has been
// silent for g_wdLimitMs it writes, once per session: logs/hang_stack.txt (RIP and the return addresses found on the main
// thread stack, as module+offset) and logs/hang.dmp (MiniDumpNormal: stacks of all threads). Read only, never resumes
// anything it did not suspend; the thread is suspended for the few milliseconds of GetThreadContext only.
namespace
{
    volatile LONGLONG g_wdLast = 0;
    volatile LONG g_wdTid = 0;
    volatile LONG g_wdStarted = 0;
    volatile LONG g_wdDone = 0;
    // 120 s: a save load blocks the main thread completely (35 s on 17.11 with 800 characters loaded); a hang is endless
    const ULONGLONG g_wdLimitMs = 120000;

    struct WdMod { ULONG_PTR base; ULONG_PTR end; char name[64]; };

    static int WdModules(WdMod* out, int cap)
    {
        int n = 0;
        HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, GetCurrentProcessId());
        if (snap == INVALID_HANDLE_VALUE) return 0;
        MODULEENTRY32 me; me.dwSize = sizeof(me);
        if (Module32First(snap, &me))
        {
            do
            {
                if (n >= cap) break;
                out[n].base = (ULONG_PTR)me.modBaseAddr;
                out[n].end = (ULONG_PTR)me.modBaseAddr + me.modBaseSize;
                _snprintf(out[n].name, sizeof(out[n].name) - 1, "%s", me.szModule);
                out[n].name[sizeof(out[n].name) - 1] = 0;
                ++n;
            } while (Module32Next(snap, &me));
        }
        CloseHandle(snap);
        return n;
    }

    static const WdMod* WdFind(const WdMod* m, int n, ULONG_PTR a)
    {
        for (int i = 0; i < n; ++i) if (a >= m[i].base && a < m[i].end) return &m[i];
        return NULL;
    }

    static void WdWriteStack(DWORD tid, ULONGLONG silent)
    {
        static WdMod mods[512];
        int nm = WdModules(mods, 512);
        FILE* f = fopen("C:/KenshiModMap/logs/hang_stack.txt", "w");
        if (!f) return;
        SYSTEMTIME st; GetLocalTime(&st);
        fprintf(f, "%04d-%02d-%02d %02d:%02d:%02d main thread %lu silent %llu ms (KMM_Native " KMM_VERSION ")\n",
                st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, tid, silent);
        for (int i = 0; i < nm; ++i) fprintf(f, "module %s %p %p\n", mods[i].name, (void*)mods[i].base, (void*)mods[i].end);
        HANDLE th = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, tid);
        if (!th) { fprintf(f, "OpenThread failed %lu\n", GetLastError()); fclose(f); return; }
        CONTEXT ctx; memset(&ctx, 0, sizeof(ctx)); ctx.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
        BOOL got = FALSE;
        static unsigned char stack[512 * 1024];
        SIZE_T have = 0;
        if (SuspendThread(th) != (DWORD)-1)
        {
            got = GetThreadContext(th, &ctx);
            if (got)
            {
                ULONG_PTR sp = (ULONG_PTR)ctx.Rsp;
                while (have + 4096 <= sizeof(stack))
                {
                    SIZE_T rd = 0;
                    if (!ReadProcessMemory(GetCurrentProcess(), (LPCVOID)(sp + have), stack + have, 4096, &rd) || rd != 4096) break;
                    have += 4096;
                }
            }
            ResumeThread(th);
        }
        CloseHandle(th);
        if (!got) { fprintf(f, "GetThreadContext failed\n"); fclose(f); return; }
        const WdMod* rm = WdFind(mods, nm, (ULONG_PTR)ctx.Rip);
        fprintf(f, "RIP %s+0x%llx\n", rm ? rm->name : "?", rm ? (unsigned long long)(ctx.Rip - rm->base) : (unsigned long long)ctx.Rip);
        fprintf(f, "stack bytes read %llu\n", (unsigned long long)have);
        int shown = 0;
        for (SIZE_T o = 0; o + 8 <= have && shown < 400; o += 8)
        {
            ULONG_PTR v = *(ULONG_PTR*)(stack + o);
            const WdMod* m = WdFind(mods, nm, v);
            if (!m) continue;
            fprintf(f, "rsp+0x%05llx %s+0x%llx\n", (unsigned long long)o, m->name, (unsigned long long)(v - m->base));
            ++shown;
        }
        fclose(f);
    }

    typedef BOOL (WINAPI *MiniDumpWriteDump_t)(HANDLE, DWORD, HANDLE, int, void*, void*, void*);

    static void WdWriteDump()
    {
        HMODULE dh = LoadLibraryA("dbghelp.dll");
        if (!dh) return;
        MiniDumpWriteDump_t fn = (MiniDumpWriteDump_t)GetProcAddress(dh, "MiniDumpWriteDump");
        if (!fn) return;
        HANDLE fh = CreateFileA("C:/KenshiModMap/logs/hang.dmp", GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (fh == INVALID_HANDLE_VALUE) return;
        fn(GetCurrentProcess(), GetCurrentProcessId(), fh, 0 /* MiniDumpNormal */, NULL, NULL, NULL);
        CloseHandle(fh);
    }

    volatile LONG g_keepArmed = 0;   // kept logs (below)
    static void KeepLogs(const char* dir);

    static DWORD WINAPI WdThread(LPVOID)
    {
        for (unsigned int tick = 0;; ++tick)
        {
            Sleep(1000);
            if (g_wdDone) return 0;
            if (g_keepArmed && tick % 60 == 0)   // 2.7.2: rolling copy of this launch's logs, off the main thread
                __try { KeepLogs("C:/KenshiModMap/logs/exit_keep/1"); } __except (EXCEPTION_EXECUTE_HANDLER) {}
            LONGLONG last = g_wdLast;
            if (!last) continue;
            ULONGLONG now = GetTickCount64();
            if (now > (ULONGLONG)last && now - (ULONGLONG)last > g_wdLimitMs)
            {
                InterlockedExchange(&g_wdDone, 1);
                __try { WdWriteStack((DWORD)g_wdTid, now - (ULONGLONG)last); } __except (EXCEPTION_EXECUTE_HANDLER) {}
                __try { WdWriteDump(); } __except (EXCEPTION_EXECUTE_HANDLER) {}
                Logf(true, "hang watchdog: main thread silent %llu ms, logs/hang_stack.txt and logs/hang.dmp written", now - (ULONGLONG)last);
                return 0;
            }
        }
    }

    // ------------------------------------------------------------ CRASH CATCHER (2.5.3, playtest 2026-11-17)
    // A crash 2 s after importing a save left no trace: Windows Error Reporting is off on this machine and the game's own
    // handler wrote no crashDump, which fits a stack overflow or heap corruption (the game handler needs both) or a filter
    // lost on the way. A vectored handler (first in line) reacts only to stack overflow and heap corruption; a top-level
    // filter, installed on the first frame (after the game's) and chained to the previous one, to any unhandled exception.
    // Both hand the exception to a writer thread made at start (its own stack) and wait for it up to 20 s: logs/crash.txt
    // (code, address and the return addresses on the faulting stack as module+offset) and logs/crash.dmp (MiniDumpNormal
    // with the exception record). Once per session; afterwards the exception goes on exactly as before.
    volatile LONG g_crDone = 0;
    volatile LONG g_crUef = 0;
    HANDLE g_crGo = NULL;
    HANDLE g_crOk = NULL;
    EXCEPTION_POINTERS* volatile g_crEp = NULL;
    volatile LONG g_crTid = 0;
    char g_tickMod[48] = "";   // name of the Lua module whose tick runs now (kmm_native.tick, written by KMM_Gov per module run)
    const char* volatile g_crHow = "";
    LPTOP_LEVEL_EXCEPTION_FILTER g_crPrev = NULL;

    struct CrExc { DWORD ThreadId; EXCEPTION_POINTERS* ExceptionPointers; BOOL ClientPointers; };   // MINIDUMP_EXCEPTION_INFORMATION

    // ------------------------------------------------------------ KEPT LOGS (2.7.2)
    // The next launch truncates KenshiLua.log and kenshi.log before this plugin loads, so they are copied while the launch
    // that wrote them is still alive: at a caught crash into logs/crash_keep/<time>/ (one folder per crash, never
    // overwritten) and every 60 s from the watchdog thread into logs/exit_keep/1 (rotated at plugin start: 1 newest, 3
    // oldest). The last minute of a launch may be missing. Nothing runs under the loader lock.
    char g_keepLua[MAX_PATH] = "";
    char g_keepGame[MAX_PATH] = "";

    // path of a module with `up` last components cut off
    static bool KeepDirOf(HMODULE mod, int up, char* out)
    {
        DWORD n = GetModuleFileNameA(mod, out, MAX_PATH);
        if (n == 0 || n >= MAX_PATH) return false;
        for (int i = 0; i < up; ++i)
        {
            char* s = strrchr(out, '\\');
            if (!s) return false;
            *s = 0;
        }
        return true;
    }

    static void KeepResolve()
    {
        char d[MAX_PATH];
        HMODULE kl = GetModuleHandleA("KenshiLua.dll");   // <mod>\plugin\KenshiLua.dll, its log is <mod>\logs\KenshiLua.log
        if (!g_keepLua[0] && kl && KeepDirOf(kl, 2, d)) _snprintf_s(g_keepLua, MAX_PATH, _TRUNCATE, "%s\\logs\\KenshiLua.log", d);
        if (!g_keepGame[0] && KeepDirOf(NULL, 1, d)) _snprintf_s(g_keepGame, MAX_PATH, _TRUNCATE, "%s\\kenshi.log", d);
    }

    static void KeepCopy(const char* src, const char* dir, const char* name)
    {
        if (!src[0]) return;
        char dst[MAX_PATH];
        _snprintf_s(dst, MAX_PATH, _TRUNCATE, "%s/%s", dir, name);
        CopyFileA(src, dst, FALSE);
    }

    static void KeepLogs(const char* dir)
    {
        CreateDirectoryA(dir, NULL);
        KeepCopy(g_keepLua, dir, "KenshiLua.log");
        KeepCopy(g_keepGame, dir, "kenshi.log");
    }

    // The crash path has 20 s: the small files first, kenshi.log (large) only after the minidump.
    static void KeepAtCrash(const SYSTEMTIME& st, char* dir)
    {
        CreateDirectoryA("C:/KenshiModMap/logs/crash_keep", NULL);
        _snprintf_s(dir, MAX_PATH, _TRUNCATE, "C:/KenshiModMap/logs/crash_keep/%04d%02d%02d_%02d%02d%02d",
                    st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
        CreateDirectoryA(dir, NULL);
        KeepCopy("C:/KenshiModMap/logs/crash.txt", dir, "crash.txt");
        KeepCopy(g_keepLua, dir, "KenshiLua.log");
    }

    // At plugin start: what the previous launch left in slot 1 moves to 2, and 2 to 3 (3 is the oldest). A launch that ended
    // before its first copy left slot 1 empty and pushes nothing out.
    static void KeepRotate()
    {
        static const char* const names[2] = { "KenshiLua.log", "kenshi.log" };
        CreateDirectoryA("C:/KenshiModMap/logs/exit_keep", NULL);
        for (int slot = 1; slot <= 3; ++slot)
        {
            char dir[MAX_PATH];
            _snprintf_s(dir, MAX_PATH, _TRUNCATE, "C:/KenshiModMap/logs/exit_keep/%d", slot);
            CreateDirectoryA(dir, NULL);
        }
        if (GetFileAttributesA("C:/KenshiModMap/logs/exit_keep/1/KenshiLua.log") == INVALID_FILE_ATTRIBUTES
            && GetFileAttributesA("C:/KenshiModMap/logs/exit_keep/1/kenshi.log") == INVALID_FILE_ATTRIBUTES) return;
        for (int slot = 2; slot >= 1; --slot)
            for (int i = 0; i < 2; ++i)
            {
                char from[MAX_PATH], to[MAX_PATH];
                _snprintf_s(from, MAX_PATH, _TRUNCATE, "C:/KenshiModMap/logs/exit_keep/%d/%s", slot, names[i]);
                _snprintf_s(to, MAX_PATH, _TRUNCATE, "C:/KenshiModMap/logs/exit_keep/%d/%s", slot + 1, names[i]);
                DeleteFileA(to);
                MoveFileA(from, to);
            }
    }


    static void CrWrite()
    {
        static WdMod mods[512];
        int nm = WdModules(mods, 512);
        EXCEPTION_POINTERS* ep = g_crEp;
        EXCEPTION_RECORD* er = ep->ExceptionRecord;
        static char keepDir[MAX_PATH] = "";
        FILE* f = fopen("C:/KenshiModMap/logs/crash.txt", "w");
        if (f)
        {
            SYSTEMTIME st; GetLocalTime(&st);
            ULONG_PTR a = (ULONG_PTR)er->ExceptionAddress;
            const WdMod* m = WdFind(mods, nm, a);
            fprintf(f, "%04d-%02d-%02d %02d:%02d:%02d crash (%s) code 0x%08lX thread %ld at %s+0x%llX (KMM_Native " KMM_VERSION ")\n",
                    st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, g_crHow, er->ExceptionCode, g_crTid,
                    m ? m->name : "?", (unsigned long long)(m ? a - m->base : a));
            fprintf(f, "tick: %s\n", g_tickMod[0] ? g_tickMod : "(none)");
            if (er->ExceptionCode == EXCEPTION_ACCESS_VIOLATION && er->NumberParameters >= 2)
                fprintf(f, "access %s 0x%llX\n", er->ExceptionInformation[0] == 1 ? "write" : (er->ExceptionInformation[0] == 8 ? "execute" : "read"),
                        (unsigned long long)er->ExceptionInformation[1]);
            static unsigned char stk[256 * 1024];
            SIZE_T have = 0;
            ULONG_PTR sp = (ULONG_PTR)ep->ContextRecord->Rsp;
            while (have + 4096 <= sizeof(stk))
            {
                SIZE_T rd = 0;
                if (!ReadProcessMemory(GetCurrentProcess(), (LPCVOID)(sp + have), stk + have, 4096, &rd) || rd != 4096) break;
                have += 4096;
            }
            int shown = 0;
            for (SIZE_T o = 0; o + 8 <= have && shown < 96; o += 8)
            {
                ULONG_PTR v = *(ULONG_PTR*)(stk + o);
                const WdMod* vm = WdFind(mods, nm, v);
                if (vm) { fprintf(f, "stack +0x%llX %s+0x%llX\n", (unsigned long long)o, vm->name, (unsigned long long)(v - vm->base)); ++shown; }
            }
            for (int i = 0; i < nm; ++i) fprintf(f, "module %s %p %p\n", mods[i].name, (void*)mods[i].base, (void*)mods[i].end);
            fclose(f);
            KeepAtCrash(st, keepDir);   // before the minidump: on 26.11 the process died while the dump was being written
        }
        HMODULE dh = LoadLibraryA("dbghelp.dll");
        MiniDumpWriteDump_t fn = dh ? (MiniDumpWriteDump_t)GetProcAddress(dh, "MiniDumpWriteDump") : NULL;
        if (!fn) return;
        HANDLE fh = CreateFileA("C:/KenshiModMap/logs/crash.dmp", GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (fh == INVALID_HANDLE_VALUE) return;
        CrExc mei; mei.ThreadId = (DWORD)g_crTid; mei.ExceptionPointers = ep; mei.ClientPointers = FALSE;
        fn(GetCurrentProcess(), GetCurrentProcessId(), fh, 0 /* MiniDumpNormal */, &mei, NULL, NULL);
        CloseHandle(fh);
        if (keepDir[0]) KeepCopy(g_keepGame, keepDir, "kenshi.log");
    }

    static DWORD WINAPI CrThread(LPVOID)
    {
        WaitForSingleObject(g_crGo, INFINITE);
        __try { CrWrite(); } __except (EXCEPTION_EXECUTE_HANDLER) {}
        SetEvent(g_crOk);
        return 0;
    }

    static void CrCatch(EXCEPTION_POINTERS* ep, const char* how)
    {
        if (!g_crGo || !g_crOk || InterlockedCompareExchange(&g_crDone, 1, 0) != 0) return;
        g_crEp = ep; g_crTid = (LONG)GetCurrentThreadId(); g_crHow = how;
        SetEvent(g_crGo);
        WaitForSingleObject(g_crOk, 20000);
    }

    static LONG CALLBACK CrVeh(EXCEPTION_POINTERS* ep)
    {
        DWORD c = ep->ExceptionRecord->ExceptionCode;
        if (c == EXCEPTION_STACK_OVERFLOW) CrCatch(ep, "stack overflow");
        else if (c == 0xC0000374) CrCatch(ep, "heap corruption");
        return EXCEPTION_CONTINUE_SEARCH;
    }

    static LONG WINAPI CrUef(EXCEPTION_POINTERS* ep)
    {
        CrCatch(ep, "unhandled");
        return g_crPrev ? g_crPrev(ep) : EXCEPTION_CONTINUE_SEARCH;
    }

    static void CrInstall()
    {
        g_crGo = CreateEventA(NULL, TRUE, FALSE, NULL);
        g_crOk = CreateEventA(NULL, TRUE, FALSE, NULL);
        if (!g_crGo || !g_crOk) { Log("crash catcher: CreateEvent failed, off", true); g_crGo = NULL; return; }
        HANDLE h = CreateThread(NULL, 256 * 1024, CrThread, NULL, 0, NULL);
        if (!h) { g_crGo = NULL; Log("crash catcher: CreateThread failed, off", true); return; }
        CloseHandle(h);
        if (!AddVectoredExceptionHandler(1, CrVeh)) Log("crash catcher: AddVectoredExceptionHandler failed", true);
        else Log("crash catcher on (stack overflow, heap corruption; unhandled filter from the first frame)", false);
        KeepResolve();
        KeepRotate();
        InterlockedExchange(&g_keepArmed, 1);
        Logf(false, "kept logs: crash -> logs/crash_keep, every 60 s -> logs/exit_keep/1 (KenshiLua.log %s, kenshi.log %s)",
             g_keepLua[0] ? "found" : "not found yet", g_keepGame[0] ? "found" : "not found");
    }
}

// 2.5.2: the heartbeat comes from every frame of GameWorld::_NV_mainLoop_GPUSensitiveStuff (salvage.cpp detour), so the
// character editor and menus, where no runtime tick runs, are not taken for a hang (17.11: false report after 120 s in
// the editor). The Lua beat from the runtime ticks stays as the fallback when the main-loop hook is not installed.
void Kmm_FrameBeat()
{
    HookLogFlush();
    InterlockedExchange64(&g_wdLast, (LONGLONG)GetTickCount64());
    InterlockedExchange(&g_wdTid, (LONG)GetCurrentThreadId());
    if (g_crGo && InterlockedCompareExchange(&g_crUef, 1, 0) == 0)
    {
        g_crPrev = SetUnhandledExceptionFilter(CrUef);   // after the game's own filter
        KeepResolve();                                    // every plugin is loaded by the first frame
    }
    if (InterlockedCompareExchange(&g_wdStarted, 1, 0) == 0)
    {
        HANDLE h = CreateThread(NULL, 64 * 1024, WdThread, NULL, 0, NULL);
        if (h) CloseHandle(h);
    }
}

// ---------------------------------------------------------------- 2.7: KO hold (KMM_Self) and a high-resolution clock (KMM_Gov)
// MedicalSystem::canGetUpWakeUp runs on a worker thread, where KenshiLua does not let Lua answer (CallbacksReference: Threading):
// the Lua override saw calls only from the main thread and never during a hold (22.11: asks=0 in 7 holds). The hook answers here:
// Lua puts the MedicalSystem pointers it holds with a deadline into a small set (ko_hold / ko_release); the hook returns false
// ("not yet") for a held one until its deadline, otherwise the engine's own answer. It only compares pointers, never reads them.
static bool InKenshiLib(const void* p);   // defined with the init code below
struct KoEntry { const void* med; ULONGLONG until; volatile LONG64 asks; volatile LONG64 nearest; };   // asks: hook answers for this hold; nearest: smallest |self - med| the hook saw while it was held
static const int KO_MAX = 16;
static KoEntry g_ko[KO_MAX];
static volatile LONG g_koN = 0;
static SRWLOCK g_koLock = SRWLOCK_INIT;
static volatile LONG64 g_koCalls = 0, g_koAsks = 0, g_koMiss = 0;
static volatile LONG g_koHooked = 0;
typedef bool (*CanGetUpFn)(void* self);
static CanGetUpFn g_canGetUpOrig = NULL;

static bool canGetUp_hook(void* self)
{
    InterlockedIncrement64(&g_koCalls);
    if (g_koN > 0)
    {
        bool held = false;
        ULONGLONG now = GetTickCount64();
        AcquireSRWLockShared(&g_koLock);
        for (int i = 0; i < KO_MAX; ++i)
            if (g_ko[i].med == self && now < g_ko[i].until) { held = true; InterlockedIncrement64(&g_ko[i].asks); break; }
        if (!held)
        {
            // asked during a hold about a pointer we do not hold: keep the distance to every live entry (a wrapper next to the object
            // or an interior pointer shows up as a small distance), atomic min
            for (int i = 0; i < KO_MAX; ++i)
            {
                if (!g_ko[i].med || now >= g_ko[i].until) continue;
                LONG64 d = (LONG64)((intptr_t)self - (intptr_t)g_ko[i].med);
                if (d < 0) d = -d;
                LONG64 cur = g_ko[i].nearest;
                while (d < cur)
                {
                    LONG64 prev = InterlockedCompareExchange64(&g_ko[i].nearest, d, cur);
                    if (prev == cur) break;
                    cur = prev;
                }
            }
        }
        ReleaseSRWLockShared(&g_koLock);
        if (held) { InterlockedIncrement64(&g_koAsks); return false; }
        InterlockedIncrement64(&g_koMiss);
    }
    return g_canGetUpOrig ? g_canGetUpOrig(self) : true;
}

static bool InstallKoHook()
{
    HMODULE kl = GetModuleHandleA("KenshiLib.dll");
    void* p = kl ? (void*)GetProcAddress(kl, "?canGetUpWakeUp@MedicalSystem@@QEAA_NXZ") : NULL;
    if (!p || !InKenshiLib(p)) { Log("ko_hook: MedicalSystem::canGetUpWakeUp export not found, hook skipped", true); return false; }
    intptr_t real = KenshiLib::GetRealAddress(p);
    if (!real) { Log("ko_hook: GetRealAddress returned 0, hook skipped", true); return false; }
    if (KenshiLib::AddHook((void*)real, (void*)&canGetUp_hook, (void**)&g_canGetUpOrig) != KenshiLib::SUCCESS || !g_canGetUpOrig)
    {
        g_canGetUpOrig = NULL;
        Log("ko_hook: AddHook(canGetUpWakeUp) failed", true);
        return false;
    }
    InterlockedExchange(&g_koHooked, 1);
    return true;
}

static const void* ArgMedical(KenshiLua_ApiV1* a, lua_State* L, int idx)
{
    if (!a->testObject) return NULL;
    void* p = a->testObject(L, idx, "KenshiLua.MedicalSystem");
    return (p && ((uintptr_t)p & 7) == 0) ? p : NULL;
}

// ---------------------------------------------------------------- drive: NPC eating and shopping goals (Tasker::score)
// Log-only hook on the exported Tasker::score (by name, never a header RVA): the original runs first and its answer is kept. For the
// food and shop task types (and RELAX_IN_TOWN_PACKAGE) it counts and writes a few lines per session: task, score, hunger, faction,
// player flag, whether Lua marked the character as needy (hungry, no food in the pack, money). The bias (drive_bias, off by default)
// multiplies the score of the food and shop goals for a character Lua marked needy (Lua marks NPCs only, never the player's people).
// Food in the pack and money are read by Lua (Tempo) and handed over with drive_mark(medical, seconds); this file only compares pointers.
// Task type numbers: counted in kenshi/Enums.h (FIND_A_SHOP 117, SHOPPING 118, BUY_SHIT 119, RELAX_IN_TOWN_PACKAGE 214,
// AQUIRE_FOOD_AT_HOMEBASE 243, GRAB_ONE_FOOD 244); 117, 243 and 244 agree with the third-party plugin's constants, 214 is by the same count.
enum { DR_FIND_SHOP = 117, DR_SHOPPING = 118, DR_BUY = 119, DR_RELAX = 214, DR_FOOD_HOME = 243, DR_FOOD_ONE = 244 };
static const int DR_NT = 6;
static const int DR_NEED_MAX = 64;
static const int DR_LOG_PER_TYPE = 3;      // lines per task type and session (unmarked and marked together)
struct DriveNeed { const void* med; ULONGLONG until; };
static DriveNeed g_need[DR_NEED_MAX];
static SRWLOCK g_needLock = SRWLOCK_INIT;
static volatile LONG g_needN = 0;
static volatile LONG g_driveHooked = 0, g_driveBias = 0;
static volatile LONG64 g_drCalls[DR_NT], g_drLogged[DR_NT], g_drBiased[DR_NT], g_drNeedySeen = 0, g_drFail = 0;
static float g_drMult = 4.0f;
typedef float (*TaskerScore_t)(void* self, void* ai);
typedef int (*TaskerKey_t)(const void* self);
typedef void* (*AIGetChar_t)(void* ai);
typedef void* (*CharGetMed_t)(void* ch);
static TaskerScore_t g_drOrig = NULL;
static TaskerKey_t g_drKey = NULL;
static AIGetChar_t g_drGetChar = NULL;
static CharGetMed_t g_drGetMed = NULL;

static int DriveSlot(int key)
{
    switch (key)
    {
    case DR_FIND_SHOP: return 0; case DR_SHOPPING: return 1; case DR_BUY: return 2;
    case DR_RELAX: return 3; case DR_FOOD_HOME: return 4; case DR_FOOD_ONE: return 5;
    }
    return -1;
}
static int DriveSlotSafe(const void* self)
{
    __try { return DriveSlot(g_drKey(self)); } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
// reads only, through exported getters: character, medical (hunger at +0x60, header field). No virtual call by a guessed slot: the
// player's people are never marked (Lua marks NPCs only), so a needy mark already means "not the player's faction".
static bool DriveRead(void* ai, void** medOut, float* hunger)
{
    __try
    {
        void* ch = g_drGetChar(ai);
        if (!ch || ((uintptr_t)ch & 7)) return false;
        void* med = g_drGetMed(ch);
        *medOut = med;
        *hunger = (med && !((uintptr_t)med & 7)) ? *(const float*)((const char*)med + 0x60) : -1.0f;
        return true;
    }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static float drive_score_hook(void* self, void* ai)
{
    float sc = g_drOrig(self, ai);
    int slot = DriveSlotSafe(self);
    if (slot < 0) return sc;
    LONG64 n = InterlockedIncrement64(&g_drCalls[slot]);
    bool foodOrShop = (slot != 3 && slot != 2);
    bool wantLog = n <= 1 && g_drLogged[slot] < DR_LOG_PER_TYPE;       // the first sight of a type, unmarked
    bool anyMark = g_needN > 0;
    if (!wantLog && !anyMark) return sc;
    void* med = NULL; float hunger = -1.0f;
    if (!DriveRead(ai, &med, &hunger)) { InterlockedIncrement64(&g_drFail); return sc; }
    bool needy = false;
    if (anyMark && med)
    {
        ULONGLONG now = GetTickCount64();
        AcquireSRWLockShared(&g_needLock);
        for (int i = 0; i < DR_NEED_MAX; ++i) if (g_need[i].med == med && now < g_need[i].until) { needy = true; break; }
        ReleaseSRWLockShared(&g_needLock);
    }
    if (needy) InterlockedIncrement64(&g_drNeedySeen);
    if ((wantLog || needy) && g_drLogged[slot] < DR_LOG_PER_TYPE)
    {
        InterlockedIncrement64(&g_drLogged[slot]);
        int key = slot == 0 ? DR_FIND_SHOP : slot == 1 ? DR_SHOPPING : slot == 2 ? DR_BUY : slot == 3 ? DR_RELAX : slot == 4 ? DR_FOOD_HOME : DR_FOOD_ONE;
        HookLogf("drive: task=%d score=%.3f hunger=%.2f needy=%d (needy = marked by Lua: an NPC, no food in pack, has money)",
             key, sc, hunger, needy ? 1 : 0);
    }
    if (g_driveBias && needy && foodOrShop && sc > 0.0f)
    {
        InterlockedIncrement64(&g_drBiased[slot]);
        return sc * g_drMult;
    }
    return sc;
}
// the character and medical getters are shared by the drive and the routine hooks: resolved once, either may be installed alone
static bool ResolveDriveHelpers()
{
    if (g_drGetChar && g_drGetMed) return true;
    HMODULE kl = GetModuleHandleA("KenshiLib.dll");
    if (!kl) return false;
    g_drGetChar = (AIGetChar_t)GetProcAddress(kl, "?getCharacter@AI@@QEAAPEAVCharacter@@XZ");
    g_drGetMed = (CharGetMed_t)GetProcAddress(kl, "?getMedical@Character@@QEAAPEAVMedicalSystem@@XZ");
    return g_drGetChar && g_drGetMed;
}
static bool InstallDriveHook(bool bias, float mult)
{
    HMODULE kl = GetModuleHandleA("KenshiLib.dll");
    if (!kl) return false;
    void* p = (void*)GetProcAddress(kl, "?score@Tasker@@QEAAMPEAVAI@@@Z");
    g_drKey = (TaskerKey_t)GetProcAddress(kl, "?key@Tasker@@QEBA?AW4TaskType@@XZ");
    ResolveDriveHelpers();
    if (!p || !InKenshiLib(p) || !g_drKey || !g_drGetChar || !g_drGetMed) { Log("drive: Tasker::score or a helper export not found, hook skipped", true); return false; }
    intptr_t real = KenshiLib::GetRealAddress(p);
    if (!real) { Log("drive: GetRealAddress returned 0, hook skipped", true); return false; }
    if (mult >= 1.0f && mult <= 50.0f) g_drMult = mult;
    InterlockedExchange(&g_driveBias, bias ? 1 : 0);
    if (KenshiLib::AddHook((void*)real, (void*)&drive_score_hook, (void**)&g_drOrig) != KenshiLib::SUCCESS || !g_drOrig)
    {
        g_drOrig = NULL;
        InterlockedExchange(&g_driveBias, 0);
        Log("drive: AddHook(Tasker::score) failed", true);
        return false;
    }
    InterlockedExchange(&g_driveHooked, 1);
    return true;
}
// drive_mark(medical, seconds) -> true | false, reason: this character is hungry with no food and has money (Lua decides)
static int L_drive_mark(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        if (!g_driveHooked) { a->pushBoolean(L, 0); a->pushString(L, "no hook"); return 2; }
        const void* med = ArgMedical(a, L, 1);
        if (!med) { a->pushBoolean(L, 0); a->pushString(L, "not a MedicalSystem"); return 2; }
        double s = a->type(L, 2) == 3 ? a->toNumber(L, 2) : 0;
        if (!(s > 0 && s <= 600)) { a->pushBoolean(L, 0); a->pushString(L, "seconds out of range"); return 2; }
        ULONGLONG now = GetTickCount64(), until = now + (ULONGLONG)(s * 1000.0);
        int slot = -1;
        AcquireSRWLockExclusive(&g_needLock);
        for (int i = 0; i < DR_NEED_MAX && slot < 0; ++i) if (g_need[i].med == med) slot = i;
        for (int i = 0; i < DR_NEED_MAX && slot < 0; ++i) if (!g_need[i].med || now >= g_need[i].until) slot = i;
        if (slot >= 0) { g_need[slot].med = med; g_need[slot].until = until; }
        LONG n = 0;
        for (int i = 0; i < DR_NEED_MAX; ++i) if (g_need[i].med && now < g_need[i].until) ++n;
        InterlockedExchange(&g_needN, n);
        ReleaseSRWLockExclusive(&g_needLock);
        if (slot < 0) { a->pushBoolean(L, 0); a->pushString(L, "full"); return 2; }
        a->pushBoolean(L, 1);
        return 1;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}
// drive_stats() -> table: hook, bias, marks live, calls per task type, player-faction hits, needy hits, biased scores
static int L_drive_stats(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        a->newTable(L);
        SetNum(a, L, "hook", (double)g_driveHooked);
        SetNum(a, L, "bias", (double)g_driveBias);
        SetNum(a, L, "marks", (double)g_needN);
        SetNum(a, L, "find_shop", (double)g_drCalls[0]);
        SetNum(a, L, "shopping", (double)g_drCalls[1]);
        SetNum(a, L, "relax", (double)g_drCalls[3]);
        SetNum(a, L, "food_home", (double)g_drCalls[4]);
        SetNum(a, L, "food_one", (double)g_drCalls[5]);
        SetNum(a, L, "needy_seen", (double)g_drNeedySeen);
        SetNum(a, L, "read_fail", (double)g_drFail);
        SetNum(a, L, "biased", (double)(g_drBiased[0] + g_drBiased[1] + g_drBiased[4] + g_drBiased[5]));
    }
    catch (...) { a->pushNil(L); }
    return 1;
}

// ---------------------------------------------------------------- routine: NPC sleep by the clock (AI::_NV_scoreGoToBed / _NV_scoreGetOutOfBed)
// Log-only hooks on the two exported bed scores (by name, never a header RVA); the original runs first. Log: score, game hour (handed by Lua
// with routine_hour), isSleeping (StateBroadcastData +0xB4 through the exported AI::getStateBroadcast; -9 = unreadable) and whether Lua marked
// the character a town resident NPC. The bias (routine_bias, off by default) only touches marked characters, never a virtual call by a guessed
// slot: at night the go-to-bed score is multiplied by routine_mult and the get-out-of-bed score divided, by day the other way round. The hour
// is believed for 150 s after Lua set it, a stale clock = no bias. 2.11: scores are counted in buckets (routine_stats bk_*), and at night a marked
// go-to-bed 0 is raised to routine_floor while get-out-of-bed is held at 0 (the scores look boolean, a multiplier moves a 0 nowhere). Marks expire, Lua marks NPC town residents only (never the player's people).
// Helpers (character and medical getters) are resolved once by ResolveDriveHelpers, so the routine hooks do not need the drive hook.
static const int RT_MARK_MAX = 96;
static const int RT_LOG_PER_FN = 3;
static DriveNeed g_rtMark[RT_MARK_MAX];
static SRWLOCK g_rtLock = SRWLOCK_INIT;
static volatile LONG g_rtN = 0, g_rtHooked = 0, g_rtBias = 0, g_rtAllowed = 0;   // 2.13: routine_bias in the json only ALLOWS the bias; Lua arms it (routine_bias(true)) behind its own crash lock file
static volatile LONG64 g_rtCalls[2], g_rtLogged[2], g_rtMarkedSeen[2], g_rtBiased[2], g_rtFail = 0, g_rtNoClock = 0;
static volatile LONG64 g_rtHourTick = 0;      // GetTickCount64 of the last routine_hour
static volatile LONG g_rtHourX100 = -1;       // hour * 100
static float g_rtMult = 3.0f, g_rtFrom = 22.0f, g_rtTo = 6.0f;
static float g_rtFloor = 0.0f;                // 2.11: a marked go-to-bed score of 0 at night is raised to this (0 = off); get-out-of-bed is held at 0 then
// score buckets: [function][band 0 day, 1 night, 2 no clock][marked][bucket 0 = 0, 1 = (0,1), 2 = exactly 1, 3 = above 1, 4 = negative or NaN]
static volatile LONG64 g_rtBuck[2][3][2][5];
typedef float (*BedScore_t)(void* self, const void* subject, const void* pos);
typedef void* (*AIGetBroadcast_t)(void* ai);
static BedScore_t g_rtOrig[2] = { NULL, NULL };
static AIGetBroadcast_t g_rtGetBc = NULL;
static bool RtIsNight(float h) { return g_rtFrom > g_rtTo ? (h >= g_rtFrom || h < g_rtTo) : (h >= g_rtFrom && h < g_rtTo); }
static int RtSleeping(void* ai)
{
    __try
    {
        if (!g_rtGetBc) return -9;
        void* bc = g_rtGetBc(ai);
        if (!bc || ((uintptr_t)bc & 7)) return -9;
        return *(const int*)((const char*)bc + 0xB4);
    }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -9; }
}
static float RtHook(int fn, void* self, const void* subject, const void* pos)
{
    float sc = g_rtOrig[fn](self, subject, pos);
    InterlockedIncrement64(&g_rtCalls[fn]);
    bool anyMark = g_rtN > 0;
    bool wantLog = g_rtLogged[fn] < 1;
    float hour = -1.0f;
    {
        LONG hx = g_rtHourX100;
        ULONGLONG age = GetTickCount64() - (ULONGLONG)g_rtHourTick;
        if (hx >= 0 && age <= 150000) hour = (float)hx / 100.0f; else if (anyMark) InterlockedIncrement64(&g_rtNoClock);
    }
    int band = hour < 0.0f ? 2 : (RtIsNight(hour) ? 1 : 0);
    int bk = (sc == 0.0f) ? 0 : (sc > 0.0f && sc < 1.0f) ? 1 : (sc == 1.0f) ? 2 : (sc > 1.0f) ? 3 : 4;
    bool marked = false;
    if (anyMark || wantLog)
    {
        void* med = NULL; float unused = -1.0f;
        if (!DriveRead(self, &med, &unused)) { InterlockedIncrement64(&g_rtFail); InterlockedIncrement64(&g_rtBuck[fn][band][0][bk]); return sc; }
        if (anyMark && med)
        {
            ULONGLONG now = GetTickCount64();
            AcquireSRWLockShared(&g_rtLock);
            for (int i = 0; i < RT_MARK_MAX; ++i) if (g_rtMark[i].med == med && now < g_rtMark[i].until) { marked = true; break; }
            ReleaseSRWLockShared(&g_rtLock);
        }
    }
    InterlockedIncrement64(&g_rtBuck[fn][band][marked ? 1 : 0][bk]);
    if (marked) InterlockedIncrement64(&g_rtMarkedSeen[fn]);
    if ((marked || wantLog) && g_rtLogged[fn] < RT_LOG_PER_FN)
    {
        InterlockedIncrement64(&g_rtLogged[fn]);
        HookLogf("routine: %s score=%.3f hour=%.2f sleeping=%d marked=%d (marked = a town resident NPC handed by Lua; hour -1 = no clock from Lua)",
             fn == 0 ? "goToBed" : "getOutOfBed", sc, hour, RtSleeping(self), marked ? 1 : 0);
    }
    if (g_rtBias && marked && hour >= 0.0f)
    {
        bool night = band == 1;
        float out = sc;
        if (night && g_rtFloor > 0.0f)
        {
            // the engine scores look boolean: a multiplier moves a 0 nowhere, so at night a 0 is raised to the floor and get-out-of-bed is held at 0
            if (fn == 0) { if (sc > 0.0f) out = sc * g_rtMult; if (out < g_rtFloor) out = g_rtFloor; }
            else out = 0.0f;
        }
        else if (sc > 0.0f)
        {
            bool up = (fn == 0) == night;        // go-to-bed at night and get-out-of-bed by day are raised, the other two lowered
            out = up ? sc * g_rtMult : sc / g_rtMult;
        }
        if (out != sc) { InterlockedIncrement64(&g_rtBiased[fn]); return out; }
    }
    return sc;
}
static float RtHookBed(void* self, const void* subject, const void* pos) { return RtHook(0, self, subject, pos); }
static float RtHookUp(void* self, const void* subject, const void* pos) { return RtHook(1, self, subject, pos); }
static bool InstallRoutineHook(bool bias, float mult, float from, float to, float floorv)
{
    HMODULE kl = GetModuleHandleA("KenshiLib.dll");
    if (!kl) return false;
    void* pb = (void*)GetProcAddress(kl, "?_NV_scoreGoToBed@AI@@QEAAMAEBVhand@@AEBVVector3@Ogre@@@Z");
    void* pu = (void*)GetProcAddress(kl, "?_NV_scoreGetOutOfBed@AI@@QEAAMAEBVhand@@AEBVVector3@Ogre@@@Z");
    g_rtGetBc = (AIGetBroadcast_t)GetProcAddress(kl, "?getStateBroadcast@AI@@QEAAPEAVStateBroadcastData@@XZ");
    if (!ResolveDriveHelpers()) { Log("routine: character or medical getter export not found, hook skipped", true); return false; }
    if (!pb || !pu || !InKenshiLib(pb) || !InKenshiLib(pu)) { Log("routine: _NV_scoreGoToBed or _NV_scoreGetOutOfBed export not found, hook skipped", true); return false; }
    intptr_t rb = KenshiLib::GetRealAddress(pb), ru = KenshiLib::GetRealAddress(pu);
    if (!rb || !ru) { Log("routine: GetRealAddress returned 0, hook skipped", true); return false; }
    if (mult >= 1.0f && mult <= 50.0f) g_rtMult = mult;
    if (from >= 0.0f && from < 24.0f && to >= 0.0f && to < 24.0f && from != to) { g_rtFrom = from; g_rtTo = to; }
    if (floorv >= 0.0f && floorv <= 10.0f) g_rtFloor = floorv;
    InterlockedExchange(&g_rtAllowed, bias ? 1 : 0);
    InterlockedExchange(&g_rtBias, 0);    // 2.13: off until Lua arms it
    if (KenshiLib::AddHook((void*)rb, (void*)&RtHookBed, (void**)&g_rtOrig[0]) != KenshiLib::SUCCESS || !g_rtOrig[0])
    { g_rtOrig[0] = NULL; InterlockedExchange(&g_rtBias, 0); Log("routine: AddHook(_NV_scoreGoToBed) failed", true); return false; }
    if (KenshiLib::AddHook((void*)ru, (void*)&RtHookUp, (void**)&g_rtOrig[1]) != KenshiLib::SUCCESS || !g_rtOrig[1])
    {
        g_rtOrig[1] = NULL;
        InterlockedExchange(&g_rtBias, 0);    // a bias on one score only would keep NPCs in bed
        Log("routine: AddHook(_NV_scoreGetOutOfBed) failed, only go-to-bed is hooked (logged, no bias)", true);
    }
    InterlockedExchange(&g_rtHooked, 1);
    return true;
}
// routine_mark(medical, seconds) -> true | false, reason: a town resident NPC (Lua decides)
static int L_routine_mark(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        if (!g_rtHooked) { a->pushBoolean(L, 0); a->pushString(L, "no hook"); return 2; }
        const void* med = ArgMedical(a, L, 1);
        if (!med) { a->pushBoolean(L, 0); a->pushString(L, "not a MedicalSystem"); return 2; }
        double s = a->type(L, 2) == 3 ? a->toNumber(L, 2) : 0;
        if (!(s > 0 && s <= 600)) { a->pushBoolean(L, 0); a->pushString(L, "seconds out of range"); return 2; }
        ULONGLONG now = GetTickCount64(), until = now + (ULONGLONG)(s * 1000.0);
        int slot = -1;
        AcquireSRWLockExclusive(&g_rtLock);
        for (int i = 0; i < RT_MARK_MAX && slot < 0; ++i) if (g_rtMark[i].med == med) slot = i;
        for (int i = 0; i < RT_MARK_MAX && slot < 0; ++i) if (!g_rtMark[i].med || now >= g_rtMark[i].until) slot = i;
        if (slot >= 0) { g_rtMark[slot].med = med; g_rtMark[slot].until = until; }
        LONG n = 0;
        for (int i = 0; i < RT_MARK_MAX; ++i) if (g_rtMark[i].med && now < g_rtMark[i].until) ++n;
        InterlockedExchange(&g_rtN, n);
        ReleaseSRWLockExclusive(&g_rtLock);
        if (slot < 0) { a->pushBoolean(L, 0); a->pushString(L, "full"); return 2; }
        a->pushBoolean(L, 1);
        return 1;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}
// routine_hour(hour 0..24) -> true: the game hour as Lua reads it (believed 150 s)
static int L_routine_hour(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        double h = a->type(L, 1) == 3 ? a->toNumber(L, 1) : -1;
        if (!(h >= 0 && h < 24)) { a->pushBoolean(L, 0); return 1; }
        InterlockedExchange(&g_rtHourX100, (LONG)(h * 100.0));
        InterlockedExchange64((volatile LONG64*)&g_rtHourTick, (LONG64)GetTickCount64());
        a->pushBoolean(L, 1);
        return 1;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}
// routine_bias(on) -> true | false: Lua arms or disarms the bed-score bias (only when the json allows it and both hooks are in)
static int L_routine_bias(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        bool on = a->type(L, 1) == LT_BOOLEAN && a->toBoolean(L, 1) != 0;
        if (on && (!g_rtAllowed || !g_rtHooked || !g_rtOrig[0] || !g_rtOrig[1])) { a->pushBoolean(L, 0); return 1; }
        InterlockedExchange(&g_rtBias, on ? 1 : 0);
        a->pushBoolean(L, 1);
        return 1;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}
static int L_routine_stats(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        a->newTable(L);
        SetNum(a, L, "hook", (double)g_rtHooked);
        SetNum(a, L, "bias", (double)g_rtBias);
        SetNum(a, L, "allowed", (double)g_rtAllowed);
        SetNum(a, L, "marks", (double)g_rtN);
        SetNum(a, L, "bed_calls", (double)g_rtCalls[0]);
        SetNum(a, L, "up_calls", (double)g_rtCalls[1]);
        SetNum(a, L, "bed_marked", (double)g_rtMarkedSeen[0]);
        SetNum(a, L, "up_marked", (double)g_rtMarkedSeen[1]);
        SetNum(a, L, "bed_biased", (double)g_rtBiased[0]);
        SetNum(a, L, "up_biased", (double)g_rtBiased[1]);
        SetNum(a, L, "no_clock", (double)g_rtNoClock);
        SetNum(a, L, "read_fail", (double)g_rtFail);
        SetNum(a, L, "floor", (double)g_rtFloor);
        // buckets: bk_<d|n|x>_<b|u>_<u|m>_<z|f|o|g|x> = day, night, no clock; bed, up; unmarked, marked; 0, (0,1), 1, >1, other
        static const char bandc[3] = { 'd', 'n', 'x' }, bkc[5] = { 'z', 'f', 'o', 'g', 'x' };
        for (int f = 0; f < 2; ++f) for (int b = 0; b < 3; ++b) for (int m = 0; m < 2; ++m) for (int k = 0; k < 5; ++k)
        {
            char key[16]; _snprintf(key, sizeof key, "bk_%c_%c_%c_%c", bandc[b], f ? 'u' : 'b', m ? 'm' : 'u', bkc[k]); key[15] = 0;
            SetNum(a, L, key, (double)g_rtBuck[f][b][m][k]);
        }
    }
    catch (...) { a->pushNil(L); }
    return 1;
}

// marks_clear() -> true: an in-game reload makes every MedicalSystem pointer held here stale; the drive and routine marks, the KO holds
// and the salvage handles are emptied (Lua calls it from the load handler and on a load-gate epoch change)
static int L_marks_clear(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        AcquireSRWLockExclusive(&g_needLock);
        for (int i = 0; i < DR_NEED_MAX; ++i) { g_need[i].med = NULL; g_need[i].until = 0; }
        InterlockedExchange(&g_needN, 0);
        ReleaseSRWLockExclusive(&g_needLock);
        AcquireSRWLockExclusive(&g_rtLock);
        for (int i = 0; i < RT_MARK_MAX; ++i) { g_rtMark[i].med = NULL; g_rtMark[i].until = 0; }
        InterlockedExchange(&g_rtN, 0);
        ReleaseSRWLockExclusive(&g_rtLock);
        for (int i = 0; i < KO_MAX; ++i) { g_ko[i].med = NULL; g_ko[i].until = 0; g_ko[i].asks = 0; g_ko[i].nearest = MAXLONG64; }
        Salvage_ClearMarks();
        a->pushBoolean(L, 1);
        return 1;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}

// ko_hold(medical, seconds) -> true | false, reason
static int L_ko_hold(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        if (!g_koHooked) { a->pushBoolean(L, 0); a->pushString(L, "no hook"); return 2; }
        const void* med = ArgMedical(a, L, 1);
        if (!med) { a->pushBoolean(L, 0); a->pushString(L, "not a MedicalSystem"); return 2; }
        double s = a->type(L, 2) == 3 ? a->toNumber(L, 2) : 0;
        if (!(s > 0 && s <= 120)) { a->pushBoolean(L, 0); a->pushString(L, "seconds out of range"); return 2; }
        ULONGLONG until = GetTickCount64() + (ULONGLONG)(s * 1000.0);
        int slot = -1;
        ULONGLONG now = GetTickCount64();
        AcquireSRWLockExclusive(&g_koLock);
        for (int i = 0; i < KO_MAX && slot < 0; ++i) if (g_ko[i].med == med) slot = i;
        for (int i = 0; i < KO_MAX && slot < 0; ++i) if (!g_ko[i].med || now >= g_ko[i].until) slot = i;
        if (slot >= 0)
        {
            if (g_ko[slot].med != med) { g_ko[slot].asks = 0; g_ko[slot].nearest = MAXLONG64; }   // a refresh of the same hold keeps its counts
            g_ko[slot].med = med; g_ko[slot].until = until;
        }
        LONG n = 0;
        for (int i = 0; i < KO_MAX; ++i) if (g_ko[i].med && now < g_ko[i].until) ++n;
        InterlockedExchange(&g_koN, n);
        ReleaseSRWLockExclusive(&g_koLock);
        if (slot < 0) { a->pushBoolean(L, 0); a->pushString(L, "full"); return 2; }
        a->pushBoolean(L, 1);
        return 1;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}

// ko_release(medical) -> true if it was held, asks (hook answers for this hold), near (smallest |self - med| the hook saw, -1 none);
// ko_release() -> every hold dropped
static int L_ko_release(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        const void* med = a->getTop(L) >= 1 ? ArgMedical(a, L, 1) : NULL;
        bool all = a->getTop(L) < 1, hit = false;
        LONG64 asks = 0, nearest = MAXLONG64;
        ULONGLONG now = GetTickCount64();
        AcquireSRWLockExclusive(&g_koLock);
        LONG n = 0;
        for (int i = 0; i < KO_MAX; ++i)
        {
            if (g_ko[i].med && (all || g_ko[i].med == med))
            {
                hit = hit || now < g_ko[i].until;
                asks += g_ko[i].asks;
                if (g_ko[i].nearest < nearest) nearest = g_ko[i].nearest;
                g_ko[i].med = NULL; g_ko[i].until = 0; g_ko[i].asks = 0; g_ko[i].nearest = MAXLONG64;
            }
            if (g_ko[i].med && now < g_ko[i].until) ++n;
        }
        InterlockedExchange(&g_koN, n);
        ReleaseSRWLockExclusive(&g_koLock);
        a->pushBoolean(L, hit ? 1 : 0);
        if (all) return 1;
        a->pushNumber(L, (double)asks);
        a->pushNumber(L, nearest == MAXLONG64 ? -1.0 : (double)nearest);
        return 3;
    }
    catch (...) { a->pushBoolean(L, 0); return 1; }
}

// ko_stats() -> {hook, calls, asks, miss, near, held}
static int L_ko_stats(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        a->newTable(L);
        SetNum(a, L, "hook", (double)g_koHooked);
        SetNum(a, L, "calls", (double)g_koCalls);
        SetNum(a, L, "asks", (double)g_koAsks);
        SetNum(a, L, "miss", (double)g_koMiss);
        LONG64 nearest = MAXLONG64;
        ULONGLONG now = GetTickCount64();
        AcquireSRWLockShared(&g_koLock);
        for (int i = 0; i < KO_MAX; ++i)
            if (g_ko[i].med && now < g_ko[i].until && g_ko[i].nearest < nearest) nearest = g_ko[i].nearest;
        ReleaseSRWLockShared(&g_koLock);
        SetNum(a, L, "near", nearest == MAXLONG64 ? -1.0 : (double)nearest);   // smallest |self - med| over live holds, -1 none seen
        SetNum(a, L, "held", (double)g_koN);
    }
    catch (...) { a->pushNil(L); }
    return 1;
}

// clock() -> seconds from QueryPerformanceCounter (sub-microsecond; os.clock in the game has 1 ms steps)
static int L_clock(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    static LARGE_INTEGER f = { 0 };
    LARGE_INTEGER t;
    if (!f.QuadPart && !QueryPerformanceFrequency(&f)) f.QuadPart = 0;
    if (!f.QuadPart || !QueryPerformanceCounter(&t)) { a->pushNil(L); return 1; }
    a->pushNumber(L, (double)t.QuadPart / (double)f.QuadPart);
    return 1;
}

// limb_menu(on): KMM_Cut tells the plugin whether the dismemberment option allows the "Amputate <limb>" menu entries
static int L_limb_menu(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try { Salvage_LimbMenu(a->type(L, 1) == LT_BOOLEAN && a->toBoolean(L, 1) != 0 ? 1 : 0); }
    catch (...) {}
    return 0;
}

// limb_take() -> nil | seq, limb, body_x, body_z, orderer_x, orderer_z  (oldest queued menu click; main thread)
static int L_limb_take(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        KmmLimbReq q;
        if (!Salvage_LimbTake(&q)) { a->pushNil(L); return 1; }
        a->pushNumber(L, (double)q.seq);
        a->pushNumber(L, (double)q.limb);
        a->pushNumber(L, (double)q.vx);
        a->pushNumber(L, (double)q.vz);
        a->pushNumber(L, (double)q.ox);
        a->pushNumber(L, (double)q.oz);
        return 6;
    }
    catch (...) { a->pushNil(L); return 1; }
}

static int L_beat(lua_State* L)
{
    Kmm_FrameBeat();
    (void)L;
    return 0;
}

// kmm_native.tick(name): the module whose Lua tick starts now ("" = none running). Plain byte copy, no allocation: the crash
// writer reads it from another thread (a torn name is possible and harmless, the buffer always ends in a zero).
static int L_tick(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    std::string s;
    if (!ArgString(a, L, 1, s)) s.clear();
    char tmp[48]; size_t n = s.size() < 47 ? s.size() : 47;
    memcpy(tmp, s.data(), n); tmp[n] = 0;
    memcpy(g_tickMod, tmp, n + 1);
    return 0;
}

// ---------------------------------------------------------------- 2.12: read-only traces (C1-C5 of docs/ideas/engine-capabilities.md)
// Every hook calls the original FIRST and keeps its answer; it only counts and queues events. Raw pointers are stored as numbers and
// never dereferenced, except Character::getMedical on a victim (exported getter, SEH) and one byte of a Platoon (SEH). The first call of
// each hook writes one line "PROBE trace_<name> ..." through the hook log ring (RE_Kenshi log), flushed on the main thread. Lua drains the
// event ring with trace_take() on the main thread (docs/modules/runtime/native.md "Traces 2.12.0").
// Events: kind 1 KO a=victim medical b=attacker character v=1 melee 2 ranged 0 none seen; 3 persist set a=platoon v=on;
// 4 persist recheck a=platoon v=_persistentSquad (0x115) or -1; 5 platoon load a=platoon; 6 alarmed notice a=sensory b=person;
// 7 takeMoney a=owner v=amount (b=1 ok); 8 takeMoneyByForce a=owner v=amount; 9 declareOccupiedTown a=owner b=town; 10 alarm state a=town v=state.
enum { TR_KO = 1, TR_PERSIST_SET = 3, TR_PERSIST_RECHECK = 4, TR_PLT_LOAD = 5, TR_NOTICE = 6, TR_MONEY = 7, TR_MONEY_FORCE = 8, TR_OCCUPY = 9, TR_ALARM = 10 };
struct TraceEv { volatile LONG ready; int kind; ULONGLONG t; double a, b; int v; };
static const int TR_RING = 512;
static TraceEv g_trEv[TR_RING];
static volatile LONG g_trHead = 0;
static LONG g_trTail = 0;                       // main thread only
static volatile LONG64 g_trDropped = 0;
static const int TR_NH = 14;
static const char* const TR_NAME[TR_NH] = { "knockout", "hit_melee", "shot", "persist_set", "persist_recheck", "plt_load", "plt_unloaded_tick",
    "see", "notice", "criminal_threat", "take_money", "take_force", "occupy", "alarm" };
enum { H_KO, H_MELEE, H_SHOT, H_PSET, H_PRECHK, H_PLOAD, H_PTICK, H_SEE, H_NOTICE, H_CRIME, H_MONEY, H_FORCE, H_OCCUPY, H_ALARM };
static volatile LONG64 g_trCalls[TR_NH];
static volatile LONG g_trHooked[TR_NH];
static volatile LONG g_trFirst[TR_NH];
static volatile LONG64 g_trKoCredit = 0, g_trKoNoCredit = 0, g_trMoneySum = 0, g_trMoneyFail = 0, g_trSeeYes = 0;
static void* g_trOrig[TR_NH];

static volatile LONG64 g_trNoRing = 0;          // events of kinds with no consumer: counted in trace_stats (kind calls), never queued
static void TrPush(int kind, const void* a, const void* b, int v)
{
    if (kind != TR_KO) { InterlockedIncrement64(&g_trNoRing); return; }   // 2.13.1: only knockouts have a consumer; the rest would push them out of the ring
    LONG i = (InterlockedIncrement(&g_trHead) - 1) & (TR_RING - 1);
    TraceEv& e = g_trEv[i];
    if (e.ready) { InterlockedIncrement64(&g_trDropped); return; }
    e.kind = kind; e.t = GetTickCount64(); e.a = (double)(uintptr_t)a; e.b = (double)(uintptr_t)b; e.v = v;
    InterlockedExchange(&e.ready, 1);
}
// first call of a hook: one PROBE line
static void TrCount(int h, const void* self)
{
    LONG64 n = InterlockedIncrement64(&g_trCalls[h]);
    if (n == 1 && InterlockedCompareExchange(&g_trFirst[h], 1, 0) == 0)
        HookLogf("PROBE trace_%s first call self=%p (hook reached; address from the KenshiLib export by name)", TR_NAME[h], self);
}

// who hit whom lately: direct-mapped by the victim's MedicalSystem pointer, written by the hit hooks, read by the knockout hook
struct HitRec { const void* med; const void* att; ULONGLONG t; int kind; };
static const int HIT_N = 64;
static HitRec g_hit[HIT_N];
static SRWLOCK g_hitLock = SRWLOCK_INIT;
static const ULONGLONG HIT_WINDOW_MS = 30000;
static const void* TrMedicalOf(void* ch)
{
    if (!g_drGetMed || !ch || ((uintptr_t)ch & 7)) return NULL;
    __try { const void* m = g_drGetMed(ch); return (m && !((uintptr_t)m & 7)) ? m : NULL; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return NULL; }
}
static void TrNoteHit(void* victim, const void* attacker, int kind)
{
    const void* med = TrMedicalOf(victim);
    if (!med) return;
    unsigned slot = (unsigned)(((uintptr_t)med >> 4) & (HIT_N - 1));
    AcquireSRWLockExclusive(&g_hitLock);
    g_hit[slot].med = med; g_hit[slot].att = attacker; g_hit[slot].t = GetTickCount64(); g_hit[slot].kind = kind;
    ReleaseSRWLockExclusive(&g_hitLock);
}

typedef int  (*MeleeFn)(void* self, int dir, void* dmg, void* who, void* atk, int combo);
typedef bool (*ShotFn)(void* self, void* attacker, void* poon, bool onPurpose);
typedef void (*KoFn)(void* self, float skill);
static int tr_melee_hook(void* self, int dir, void* dmg, void* who, void* atk, int combo)
{
    int r = ((MeleeFn)g_trOrig[H_MELEE])(self, dir, dmg, who, atk, combo);
    TrCount(H_MELEE, self);
    TrNoteHit(self, who, 1);
    return r;
}
static bool tr_shot_hook(void* self, void* attacker, void* poon, bool onPurpose)
{
    bool r = ((ShotFn)g_trOrig[H_SHOT])(self, attacker, poon, onPurpose);
    TrCount(H_SHOT, self);
    TrNoteHit(self, attacker, 2);
    return r;
}
static void tr_ko_hook(void* self, float skill)
{
    ((KoFn)g_trOrig[H_KO])(self, skill);
    TrCount(H_KO, self);
    const void* att = NULL; int kind = 0;
    unsigned slot = (unsigned)(((uintptr_t)self >> 4) & (HIT_N - 1));
    AcquireSRWLockShared(&g_hitLock);
    if (g_hit[slot].med == self && GetTickCount64() - g_hit[slot].t <= HIT_WINDOW_MS) { att = g_hit[slot].att; kind = g_hit[slot].kind; }
    ReleaseSRWLockShared(&g_hitLock);
    if (kind) InterlockedIncrement64(&g_trKoCredit); else InterlockedIncrement64(&g_trKoNoCredit);
    TrPush(TR_KO, self, att, kind);
}

typedef void (*PltBoolFn)(void* self, bool on);
typedef void (*PltVoidFn)(void* self);
typedef void (*PltPtrFn)(void* self, void* p);
static int PltPersistFlag(void* self)
{
    __try { return *((const unsigned char*)self + 0x115) ? 1 : 0; }   // Platoon::_persistentSquad (header offset, not yet read on Steam)
    __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
static void tr_pset_hook(void* self, bool on)
{
    ((PltBoolFn)g_trOrig[H_PSET])(self, on);
    TrCount(H_PSET, self);
    TrPush(TR_PERSIST_SET, self, NULL, on ? 1 : 0);
}
static void tr_precheck_hook(void* self)
{
    ((PltVoidFn)g_trOrig[H_PRECHK])(self);
    TrCount(H_PRECHK, self);
    TrPush(TR_PERSIST_RECHECK, self, NULL, PltPersistFlag(self));
}
static void tr_pload_hook(void* self, void* state)
{
    ((PltPtrFn)g_trOrig[H_PLOAD])(self, state);
    TrCount(H_PLOAD, self);
    TrPush(TR_PLT_LOAD, self, NULL, 0);
}
static void tr_ptick_hook(void* self)
{
    ((PltVoidFn)g_trOrig[H_PTICK])(self);
    TrCount(H_PTICK, self);          // count only: runs for every unloaded squad
}

typedef bool (*SeeFn)(void* self, void* who);
typedef void (*NoticeFn)(void* self, void* who, bool alarmed);
typedef void (*CrimeFn)(void* self, const void* h);
static bool tr_see_hook(void* self, void* who)
{
    bool r = ((SeeFn)g_trOrig[H_SEE])(self, who);
    TrCount(H_SEE, self);
    if (r) InterlockedIncrement64(&g_trSeeYes);
    return r;
}
static void tr_notice_hook(void* self, void* who, bool alarmed)
{
    ((NoticeFn)g_trOrig[H_NOTICE])(self, who, alarmed);
    TrCount(H_NOTICE, self);
    if (alarmed) TrPush(TR_NOTICE, self, who, 1);
}
static void tr_crime_hook(void* self, const void* h)
{
    ((CrimeFn)g_trOrig[H_CRIME])(self, h);
    TrCount(H_CRIME, self);
}

typedef bool (*MoneyFn)(void* self, int n);
typedef void (*ForceFn)(void* self, int n);
typedef void (*OccupyFn)(void* self, void* town);
typedef void (*AlarmFn)(void* self, int state);
static bool tr_money_hook(void* self, int n)
{
    bool r = ((MoneyFn)g_trOrig[H_MONEY])(self, n);
    TrCount(H_MONEY, self);
    if (r) InterlockedAdd64(&g_trMoneySum, n); else InterlockedIncrement64(&g_trMoneyFail);
    TrPush(TR_MONEY, self, r ? (const void*)1 : NULL, n);
    return r;
}
static void tr_force_hook(void* self, int n)
{
    ((ForceFn)g_trOrig[H_FORCE])(self, n);
    TrCount(H_FORCE, self);
    TrPush(TR_MONEY_FORCE, self, NULL, n);
}
static void tr_occupy_hook(void* self, void* town)
{
    ((OccupyFn)g_trOrig[H_OCCUPY])(self, town);
    TrCount(H_OCCUPY, self);
    TrPush(TR_OCCUPY, self, town, 0);
}
static void tr_alarm_hook(void* self, int state)
{
    ((AlarmFn)g_trOrig[H_ALARM])(self, state);
    TrCount(H_ALARM, self);
    TrPush(TR_ALARM, self, NULL, state);
}

static bool TrInstall(int h, const char* symbol, void* detour)
{
    HMODULE kl = GetModuleHandleA("KenshiLib.dll");
    void* p = kl ? (void*)GetProcAddress(kl, symbol) : NULL;
    if (!p || !InKenshiLib(p)) { Logf(true, "trace %s: export not found, hook skipped", TR_NAME[h]); return false; }
    intptr_t real = KenshiLib::GetRealAddress(p);
    if (!real) { Logf(true, "trace %s: GetRealAddress returned 0, hook skipped", TR_NAME[h]); return false; }
    void* orig = NULL;
    if (KenshiLib::AddHook((void*)real, detour, &orig) != KenshiLib::SUCCESS || !orig) { Logf(true, "trace %s: AddHook failed", TR_NAME[h]); return false; }
    g_trOrig[h] = orig;
    InterlockedExchange(&g_trHooked[h], 1);
    return true;
}
static void InstallTraces(bool ko, bool persist, bool sense, bool money)
{
    ResolveDriveHelpers();   // getMedical for the victim of a hit
    int n = 0;
    if (ko)
    {
        n += TrInstall(H_KO, "?knockout@MedicalSystem@@QEAAXM@Z", (void*)&tr_ko_hook);
        n += TrInstall(H_MELEE, "?_NV_hitByMeleeAttack@Character@@QEAA?AW4HitMaterialType@@W4CutDirection@@AEAVDamages@@PEAV1@PEAVCombatTechniqueData@@H@Z", (void*)&tr_melee_hook);
        n += TrInstall(H_SHOT, "?iShotYou@Character@@QEAA_NPEAV1@PEAVHarpoon@@_N@Z", (void*)&tr_shot_hook);
    }
    if (persist)
    {
        n += TrInstall(H_PSET, "?setPersistentSquad@Platoon@@QEAAX_N@Z", (void*)&tr_pset_hook);
        n += TrInstall(H_PRECHK, "?_NV_reCheckPersistenceOnUnload@Platoon@@QEAAXXZ", (void*)&tr_precheck_hook);
        n += TrInstall(H_PLOAD, "?_NV_loadStateData@Platoon@@QEAAXPEAVGameData@@@Z", (void*)&tr_pload_hook);
        n += TrInstall(H_PTICK, "?_NV_periodicUpdate_unloaded@Platoon@@QEAAXXZ", (void*)&tr_ptick_hook);
    }
    if (sense)
    {
        n += TrInstall(H_SEE, "?canISeeThisGuy@SensoryData@@QEAA_NPEAVCharacter@@@Z", (void*)&tr_see_hook);
        n += TrInstall(H_NOTICE, "?noticeThisPerson@SensoryData@@QEAAXPEAVCharacter@@_N@Z", (void*)&tr_notice_hook);
        n += TrInstall(H_CRIME, "?notifyCriminalThreat@SensoryData@@QEAAXAEBVhand@@@Z", (void*)&tr_crime_hook);
    }
    if (money)
    {
        n += TrInstall(H_MONEY, "?_NV_takeMoney@Ownerships@@QEAA_NH@Z", (void*)&tr_money_hook);
        n += TrInstall(H_FORCE, "?_NV_takeMoneyByForce@Ownerships@@QEAAXH@Z", (void*)&tr_force_hook);
        n += TrInstall(H_OCCUPY, "?declareOccupiedTown@Ownerships@@QEAAXPEAVTownBase@@@Z", (void*)&tr_occupy_hook);
        n += TrInstall(H_ALARM, "?_NV_setAlarmState@TownBase@@QEAAXW4TownAlarmState@@@Z", (void*)&tr_alarm_hook);
    }
    Logf(false, "traces installed: %d hooks (ko %d, persist %d, sense %d, money %d); first call of each writes a PROBE trace_ line", n, ko ? 1 : 0, persist ? 1 : 0, sense ? 1 : 0, money ? 1 : 0);
}

// trace_id(obj) -> number | nil: the raw pointer of a MedicalSystem, a Character, a Platoon or a town, to match the numbers in trace_take events
static int L_trace_id(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        if (!a->testObject) { a->pushNil(L); return 1; }
        static const char* const mt[] = { "KenshiLua.MedicalSystem", "KenshiLua.Character", "KenshiLua.CharacterHuman", "KenshiLua.CharacterAnimal",
                                          "KenshiLua.Platoon", "KenshiLua.ActivePlatoon", "KenshiLua.TownBase" };
        for (size_t i = 0; i < sizeof(mt) / sizeof(mt[0]); ++i)
        {
            void* p = a->testObject(L, 1, mt[i]);
            if (p && ((uintptr_t)p & 7) == 0) { a->pushNumber(L, (double)(uintptr_t)p); return 1; }
        }
        a->pushNil(L);
    }
    catch (...) { a->pushNil(L); }
    return 1;
}
// trace_take() -> nil | kind, a, b, v, age_ms  (oldest queued event; main thread only)
static int L_trace_take(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        LONG head = g_trHead;
        if (head - g_trTail > TR_RING) g_trTail = head - TR_RING;     // overrun: the oldest were overwritten or dropped
        while (g_trTail != head)
        {
            TraceEv& e = g_trEv[g_trTail & (TR_RING - 1)];
            if (!e.ready) { ++g_trTail; continue; }                     // dropped slot
            int kind = e.kind, v = e.v; double pa = e.a, pb = e.b; ULONGLONG t = e.t;
            InterlockedExchange(&e.ready, 0);
            ++g_trTail;
            a->pushNumber(L, (double)kind); a->pushNumber(L, pa); a->pushNumber(L, pb); a->pushNumber(L, (double)v);
            a->pushNumber(L, (double)(GetTickCount64() - t));
            return 5;
        }
        a->pushNil(L);
    }
    catch (...) { a->pushNil(L); }
    return 1;
}
// trace_stats() -> {hooked, <name>_calls..., ko_credit, ko_nocredit, money_sum, money_fail, see_yes, dropped, pending}
static int L_trace_stats(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    try
    {
        a->newTable(L);
        int hooked = 0;
        for (int h = 0; h < TR_NH; ++h)
        {
            hooked += g_trHooked[h] ? 1 : 0;
            char key[40]; _snprintf(key, sizeof key, "%s_calls", TR_NAME[h]); key[39] = 0;
            SetNum(a, L, key, (double)g_trCalls[h]);
        }
        SetNum(a, L, "hooked", (double)hooked);
        SetNum(a, L, "ko_credit", (double)g_trKoCredit);
        SetNum(a, L, "ko_nocredit", (double)g_trKoNoCredit);
        SetNum(a, L, "money_sum", (double)g_trMoneySum);
        SetNum(a, L, "money_fail", (double)g_trMoneyFail);
        SetNum(a, L, "see_yes", (double)g_trSeeYes);
        SetNum(a, L, "dropped", (double)g_trDropped);
        SetNum(a, L, "no_ring", (double)g_trNoRing);
        SetNum(a, L, "pending", (double)(g_trHead - g_trTail));
    }
    catch (...) { a->pushNil(L); }
    return 1;
}

static const KenshiLua_Reg g_funcs[] = {
    { "ws_set", L_ws_set },
    { "ws_clear", L_ws_clear },
    { "ws_clear_all", L_ws_clear_all },
    { "ws_get", L_ws_get },
    { "ws_hook_active", L_ws_hook_active },
    { "ws_stats", L_ws_stats },
    { "faction_force", L_faction_force },
    { "version", L_version },
    { "smoke_load", L_smoke_load },
    { "remember_lt", L_remember_lt },
    { "memory_lt", L_memory_lt },
    { "beat", L_beat },
    { "tick", L_tick },
    { "snap_read", L_snap_read },
    { "ko_hold", L_ko_hold },
    { "ko_release", L_ko_release },
    { "ko_stats", L_ko_stats },
    { "drive_mark", L_drive_mark },
    { "drive_stats", L_drive_stats },
    { "routine_mark", L_routine_mark },
    { "routine_hour", L_routine_hour },
    { "routine_stats", L_routine_stats },
    { "routine_bias", L_routine_bias },
    { "marks_clear", L_marks_clear },
    { "clock", L_clock },
    { "limb_menu", L_limb_menu },
    { "limb_take", L_limb_take },
    { "trace_id", L_trace_id },
    { "trace_take", L_trace_take },
    { "trace_stats", L_trace_stats },
    { NULL, NULL }
};

static int OpenModule(lua_State* L)
{
    KenshiLua_ApiV1* a = Api();
    if (!a) return 0;
    a->newTable(L);
    a->registerFunctions(L, g_funcs);
    return 1;
}

// For package.loadlib("KMM_Native.dll", "luaopen_kmm_native") when KenshiLua was not ready during startPlugin.
extern "C" __declspec(dllexport) int luaopen_kmm_native(lua_State* L)
{
    try { return OpenModule(L); }
    catch (...) { return 0; }
}

// ---------------------------------------------------------------- config
static std::string ModuleDir()
{
    HMODULE self = NULL;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCSTR)&luaopen_kmm_native, &self))
        return std::string();
    char path[MAX_PATH];
    DWORD n = GetModuleFileNameA(self, path, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return std::string();
    std::string p(path, n);
    size_t slash = p.find_last_of("\\/");
    return slash == std::string::npos ? std::string() : p.substr(0, slash);
}

static bool ReadSmallFile(const std::string& path, std::string& out)
{
    FILE* f = NULL;
    if (fopen_s(&f, path.c_str(), "rb") != 0 || !f) return false;
    char buf[1024];
    size_t n;
    out.clear();
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0 && out.size() < 65536) out.append(buf, n);
    fclose(f);
    return true;
}

// value token after "key": ; empty if not found
static std::string JsonToken(const std::string& js, const char* key)
{
    std::string pat = std::string("\"") + key + "\"";
    size_t p = js.find(pat);
    if (p == std::string::npos) return std::string();
    p = js.find(':', p + pat.size());
    if (p == std::string::npos) return std::string();
    ++p;
    while (p < js.size() && (js[p] == ' ' || js[p] == '\t' || js[p] == '\r' || js[p] == '\n')) ++p;
    size_t e = p;
    if (p < js.size() && js[p] == '"')
    {
        e = js.find('"', p + 1);
        return e == std::string::npos ? std::string() : js.substr(p + 1, e - p - 1);
    }
    while (e < js.size() && js[e] != ',' && js[e] != '}' && js[e] != ' ' && js[e] != '\r' && js[e] != '\n' && js[e] != '\t') ++e;
    return js.substr(p, e - p);
}

// ---------------------------------------------------------------- init
// ÐÐ´Ñ€ÐµÑ Ð¾Ð±ÑÐ·Ð°Ð½ Ð»ÐµÐ¶Ð°Ñ‚ÑŒ Ð²Ð½ÑƒÑ‚Ñ€Ð¸ KenshiLib.dll, Ð¸Ð½Ð°Ñ‡Ðµ GetRealAddress Ð¿Ð°Ð´Ð°ÐµÑ‚ Ð½Ð° assert (Ð° Ð½Ðµ Ð²Ð¾Ð·Ð²Ñ€Ð°Ñ‰Ð°ÐµÑ‚ 0).
static bool InKenshiLib(const void* p)
{
    HMODULE m = GetModuleHandleA("KenshiLib.dll");
    if (!m || !p) return false;
    const unsigned char* base = (const unsigned char*)m;
    const IMAGE_DOS_HEADER* dos = (const IMAGE_DOS_HEADER*)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    const IMAGE_NT_HEADERS* nt = (const IMAGE_NT_HEADERS*)(base + dos->e_lfanew);
    const unsigned char* q = (const unsigned char*)p;
    return q >= base && q < base + nt->OptionalHeader.SizeOfImage;
}

static bool InstallWsHook()
{
    // member function pointers -> addresses of the KenshiLib import thunks, translated by GetRealAddress
    bool (WorldEventStateQuery::*pIsTrue)() const = &WorldEventStateQuery::isTrue;
    WorldEventStateQuery* (*pGet)(GameData*) = &WorldEventStateQuery::getFromData;
    if (sizeof(pIsTrue) != sizeof(void*)) { Log("unexpected member pointer size", true); return false; }
    void* isTrueThunk = NULL;
    memcpy(&isTrueThunk, &pIsTrue, sizeof(void*));
    if (!InKenshiLib(isTrueThunk) || !InKenshiLib((void*)pGet))
    {
        Logf(true, "function address outside KenshiLib.dll (isTrue %p, getFromData %p), ws hook skipped", isTrueThunk, (void*)pGet);
        return false;
    }
    intptr_t isTrueReal = KenshiLib::GetRealAddress(isTrueThunk);
    intptr_t getReal = KenshiLib::GetRealAddress((void*)pGet);
    if (!isTrueReal || !getReal) { Log("GetRealAddress returned 0, ws hook skipped", true); return false; }

    g_t = new Tables();
    InitializeSRWLock(&g_t->lock);

    // getFromData first: maps query -> GameData stringID (WorldEventStateQuery does not store it)
    if (KenshiLib::AddHook((void*)getReal, (void*)&getFromData_hook, (void**)&g_getFromDataOrig) != KenshiLib::SUCCESS || !g_getFromDataOrig)
    {
        Log("AddHook(getFromData) failed, ws hook skipped", true);
        g_getFromDataOrig = NULL;
        return false;
    }
    InterlockedExchange(&g_getHookInstalled, 1);
    if (KenshiLib::AddHook((void*)isTrueReal, (void*)&isTrue_hook, (void**)&g_isTrueOrig) != KenshiLib::SUCCESS || !g_isTrueOrig)
    {
        // getFromData hook stays (a pass-through that only records sids); overrides stay disabled
        Log("AddHook(isTrue) failed, overrides disabled", true);
        g_isTrueOrig = NULL;
        return false;
    }
    InterlockedExchange(&g_hookInstalled, 1);
    return true;
}


// exported by name from KenshiLib.dll (see tools\cpp\lib\KenshiLib.def); the _NV_ body lives at the same address as the virtual
static const char TIP_SYM_TAIL[] = "QEAAXAEAV?$vector@VStringPair@@V?$STLAllocator@VStringPair@@V?$CategorisedAllocPolicy@$0A@@Ogre@@@Ogre@@@std@@@Z";
static bool InstallTipHook(const char* cls, void* detour, void** orig)
{
    HMODULE kl = GetModuleHandleA("KenshiLib.dll");
    if (!kl) return false;
    std::string sym = std::string("?_NV_getTooltipData1@") + cls + "@@" + TIP_SYM_TAIL;
    void* p = (void*)GetProcAddress(kl, sym.c_str());
    if (!p || !InKenshiLib(p)) { Logf(true, "tooltip: %s::getTooltipData1 export not found, hook skipped", cls); return false; }
    intptr_t real = KenshiLib::GetRealAddress(p);
    if (!real) { Logf(true, "tooltip: GetRealAddress(%s) returned 0, hook skipped", cls); return false; }
    if (KenshiLib::AddHook((void*)real, detour, orig) != KenshiLib::SUCCESS || !*orig)
    {
        Logf(true, "tooltip: AddHook(%s) failed", cls);
        *orig = NULL;
        return false;
    }
    InterlockedIncrement(&g_ttHooks);
    return true;
}

static void InstallTooltipHooks()
{
    HMODULE exe = GetModuleHandleA(NULL);
    const IMAGE_DOS_HEADER* dos = (const IMAGE_DOS_HEADER*)exe;
    if (!exe || dos->e_magic != IMAGE_DOS_SIGNATURE) { Log("tooltip: cannot read exe image, compaction off", true); return; }
    const IMAGE_NT_HEADERS* nt = (const IMAGE_NT_HEADERS*)((const unsigned char*)exe + dos->e_lfanew);
    g_exeBase = (const unsigned char*)exe;
    g_exeSize = nt->OptionalHeader.SizeOfImage;
    if (!GetModuleHandleA("msvcr100.dll")) { Log("tooltip: msvcr100.dll not loaded in the process (CRT differs from the game), compaction off", true); return; }
    bool a = InstallTipHook("InventoryItemBase", (void*)&tip_base_hook, (void**)&g_tipOrigBase);
    bool b = InstallTipHook("Sword", (void*)&tip_sword_hook, (void**)&g_tipOrigSword);
    bool c = InstallTipHook("Crossbow", (void*)&tip_xbow_hook, (void**)&g_tipOrigXbow);
    Logf(false, "tooltip compaction hooks: InventoryItemBase=%d Sword=%d Crossbow=%d", a ? 1 : 0, b ? 1 : 0, c ? 1 : 0);
}

static void StartPluginImpl()
{
    Log("starting v" KMM_VERSION, false);

    std::string dir = ModuleDir();
    std::string js;
    if (dir.empty() || !ReadSmallFile(dir + "\\kmm_native.json", js))
    {
        Log("kmm_native.json not found next to the DLL, plugin disabled", true);
        return;
    }
    std::string en = JsonToken(js, "enabled");
    std::string ws = JsonToken(js, "ws_hook");
    std::string gv = JsonToken(js, "game_version");
    g_enabled = (en == "true");
    g_wsHook = (ws == "true");
    std::string ff = JsonToken(js, "faction_force");
    bool wantForce = (ff != "false");     // default true
    g_ttWanted = (JsonToken(js, "tooltip_compact") != "false");   // default true
    if (gv.empty()) gv = KMM_EXPECTED_GAME_VERSION;
    if (!g_enabled) { Log("enabled=false (or unreadable) in kmm_native.json, nothing hooked", false); return; }
    CrInstall();

    // game version gate: the KenshiLib RVAs we rely on are for this exact version
    try
    {
        KenshiLib::BinaryVersion v = KenshiLib::GetKenshiVersion();
        std::string ver = v.GetVersion();
        Logf(false, "game version reported by KenshiLib: %s (expected %s)", ver.c_str(), gv.c_str());
        if (v.GetPlatform() == KenshiLib::BinaryVersion::UNKNOWN || ver != gv)
        {
            Log("unknown game version, nothing hooked", true);
            return;
        }
    }
    catch (...) { Log("version check threw, nothing hooked", true); return; }

    // 2.4: "Salvage Parts" / "Butcher" context-menu entries (salvage.cpp). Independent of KenshiLua; rules are data.
    if (JsonToken(js, "salvage") != "false")
    {
        std::string rules = JsonToken(js, "salvage_rules");
        std::string off = JsonToken(js, "salvage_off");
        if (rules.empty()) rules = "C:/KenshiModMap/rules/salvage.json";
        if (off.empty()) off = "C:/KenshiModMap/state/salvage.off";
        Salvage_Install(rules.c_str(), off.c_str());
    }
    else Log("salvage=false in kmm_native.json, salvage menu not installed", false);

    // KenshiLua must be loaded with a compatible ABI, otherwise nobody could ever set an override
    if (!GetModuleHandleA("KenshiLua.dll"))
    {
        Log("KenshiLua.dll is not loaded, nothing hooked", true);
        return;
    }
    KenshiLua::Detail::GetApi();   // negotiates ABI and fills the status
    if (KenshiLua::Detail::GetLastStatus() == KENSHILUA_STATUS_UNSUPPORTED_VERSION)
    {
        Log("KenshiLua SDK ABI not supported, nothing hooked", true);
        return;
    }

    g_forceRead = wantForce;
    g_memory = (JsonToken(js, "native_memory") != "false");   // default true
    Logf(false, "native_memory (remember_lt/memory_lt) %s", g_memory ? "on" : "off");

    if (g_wsHook)
    {
        if (InstallWsHook()) Log("WorldEventStateQuery::isTrue hook installed", false);
    }
    else Log("ws_hook=false, hook not installed", false);

    if (JsonToken(js, "ko_hook") != "false")   // default true: KMM_Self KO hold (rules/features.json ko_hold switches its use in Lua)
    {
        if (InstallKoHook()) Log("MedicalSystem::canGetUpWakeUp hook installed (ko_hold)", false);
    }
    else Log("ko_hook=false in kmm_native.json, KO hook not installed", false);

    // NPC eating and shopping drive (docs/modules/runtime/native.md): log-only by default; the bias is a second switch, off
    {
        bool dl = (JsonToken(js, "drive_log") != "false");        // default true: counters and a few log lines
        bool db = (JsonToken(js, "drive_bias") == "true");        // default false
        std::string dm = JsonToken(js, "drive_mult");
        float mult = dm.empty() ? 4.0f : (float)atof(dm.c_str());
        if (dl || db)
        {
            if (InstallDriveHook(db, mult)) Logf(false, "Tasker::score hook installed (drive, bias %s, x%.1f)", db ? "on" : "off", g_drMult);
        }
        else Log("drive_log=false and drive_bias=false in kmm_native.json, drive hook not installed", false);
    }

    // NPC routine: the two bed scores, log-only by default; the bias is a second switch, off (docs/modules/runtime/native.md)
    {
        bool rl = (JsonToken(js, "routine_log") != "false");      // default true
        bool rb = (JsonToken(js, "routine_bias") == "true");      // default false
        std::string rm = JsonToken(js, "routine_mult"), rf = JsonToken(js, "routine_night_from"), rt = JsonToken(js, "routine_night_to");
        float mult = rm.empty() ? 3.0f : (float)atof(rm.c_str());
        float from = rf.empty() ? 22.0f : (float)atof(rf.c_str());
        float to = rt.empty() ? 6.0f : (float)atof(rt.c_str());
        std::string rfl = JsonToken(js, "routine_floor");
        float floorv = rfl.empty() ? 0.0f : (float)atof(rfl.c_str());
        if (rl || rb)
        {
            if (InstallRoutineHook(rb, mult, from, to, floorv)) Logf(false, "bed score hooks installed (routine, bias %s, allowed %d, x%.1f, night %.0f-%.0f, floor %.1f)", g_rtBias ? "on" : "off", (int)g_rtAllowed, g_rtMult, g_rtFrom, g_rtTo, g_rtFloor);
        }
        else Log("routine_log=false and routine_bias=false in kmm_native.json, bed hooks not installed", false);
    }

    // 2.12 read-only traces (C1-C5): knockout credit, squad persistence and money events default on; senses default off (hot AI thread)
    {
        bool tk = (JsonToken(js, "trace_ko") != "false"), tp = (JsonToken(js, "trace_persist") != "false");
        bool ts = (JsonToken(js, "trace_sense") == "true"), tm = (JsonToken(js, "trace_money") != "false");
        // 2.13.1 crash lock: two hooks share targets with KenshiLua's own hooks. Lock present at start = the last session ended inside the install or the first
        // trace calls: skip the traces this session and remove the lock (the next session tries again). Absent: write it; Lua (Gov trace drain) removes it after the
        // first successful drain and 120 s of play.
        std::string tlock = JsonToken(js, "trace_lock");
        if (tlock.empty()) tlock = "C:/KenshiModMap/state/probe_native_traces.lock";
        if ((tk || tp || ts || tm) && GetFileAttributesA(tlock.c_str()) != INVALID_FILE_ATTRIBUTES)
        {
            DeleteFileA(tlock.c_str());
            Log("trace hooks skipped for this session: state/probe_native_traces.lock was left by the last session (lock removed, the next session tries again)", true);
        }
        else if (tk || tp || ts || tm)
        {
            HANDLE lh = CreateFileA(tlock.c_str(), GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
            if (lh != INVALID_HANDLE_VALUE) { DWORD wr = 0; WriteFile(lh, "traces", 6, &wr, NULL); CloseHandle(lh); }
            InstallTraces(tk, tp, ts, tm);
        }
        else Log("all trace_* switches off in kmm_native.json, trace hooks not installed", false);
    }

    if (g_ttWanted) InstallTooltipHooks();
    else Log("tooltip_compact=false, tooltip hooks not installed", false);

    if (KenshiLua::IsAvailable())
    {
        std::string err;
        if (KenshiLua::RegisterModule("kmm_native", OpenModule, &err) == KenshiLua::STATUS_OK)
        {
            g_luaRegistered = true;
            Log("Lua module kmm_native registered", false);
        }
        else
            Logf(true, "RegisterModule failed: %s (Lua adapter falls back to package.loadlib)", err.c_str());
    }
    else
        Log("KenshiLua not initialized yet; Lua adapter will load the module via package.loadlib", false);
}

// RE_Kenshi looks this symbol up by its C++ mangled name ?startPlugin@@YAXXZ.
__declspec(dllexport) void startPlugin()
{
    try { StartPluginImpl(); }
    catch (...) { Log("exception during startPlugin, plugin inert", true); }
}

BOOL APIENTRY DllMain(HMODULE, DWORD, LPVOID) { return TRUE; }
