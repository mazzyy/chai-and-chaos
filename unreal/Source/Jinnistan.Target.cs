using UnrealBuildTool;

public class JinnistanTarget : TargetRules
{
	public JinnistanTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Jinnistan");
	}
}
