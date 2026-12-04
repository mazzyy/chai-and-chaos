using UnrealBuildTool;

public class Jinnistan : ModuleRules
{
	public Jinnistan(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "ChaosVehicles", "Slate", "SlateCore", "MediaAssets", "Media", "AudioMixer" });
	}
}
