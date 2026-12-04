using UnrealBuildTool;

public class JinnistanEditorTarget : TargetRules
{
	public JinnistanEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Jinnistan");
	}
}
