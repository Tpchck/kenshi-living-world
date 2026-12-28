using Meitou.Simulation;

namespace Kmm.Meitou;

/// <summary>
/// Player-initiated Living World commands queued from host-thread UI callbacks
/// (dialogue replies, character panel lines, right-click menu verbs).
/// </summary>
public sealed record AskLocalIntelCommand(CharacterId Npc, CharacterId Player) : SimCommand;

public sealed record CoolWatchHeatCommand(CharacterId Npc, CharacterId Player) : SimCommand;

public sealed record FieldPatchArmourCommand(CharacterId Character) : SimCommand;

public sealed record RepairSquadArmourCommand(CharacterId Npc, CharacterId Player) : SimCommand;

public sealed record AcceptContractCommand(int ContractId) : SimCommand;

public sealed record AbandonContractCommand(int ContractId) : SimCommand;

public sealed record AskContractsCommand(CharacterId Npc, CharacterId Player) : SimCommand;

public sealed record AskTradeTipCommand(CharacterId Npc, CharacterId Player) : SimCommand;

public sealed record BrokerAmnestyCommand(CharacterId Npc, CharacterId Player) : SimCommand;
