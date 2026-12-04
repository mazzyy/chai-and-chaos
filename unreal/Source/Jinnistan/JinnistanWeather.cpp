#include "JinnistanWeather.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Per-preset target "look". Eased into each tick so weather changes are smooth, not instant.
	struct FPresetLook { float SunMul, FogMul, SkyMul, RainT, DustT; FLinearColor FogColor; };
	FPresetLook LookFor(EJinnWeather P)
	{
		switch (P)
		{
		case EJinnWeather::Cloudy:    return { 0.72f, 1.5f, 1.12f, 0.f, 0.f, FLinearColor(0.56f, 0.56f, 0.57f) };
		case EJinnWeather::Overcast:  return { 0.42f, 2.3f, 1.25f, 0.f, 0.f, FLinearColor(0.58f, 0.59f, 0.62f) };
		case EJinnWeather::Rain:      return { 0.30f, 3.0f, 1.05f, 1.f, 0.f, FLinearColor(0.50f, 0.52f, 0.56f) };
		case EJinnWeather::DustStorm: return { 0.55f, 4.5f, 0.70f, 0.f, 1.f, FLinearColor(0.80f, 0.49f, 0.24f) };
		case EJinnWeather::Clear:
		// pale, bright, dusty haze; keep equal to FOG_COLOR in tools/unreal/hero_place.py
		default:                      return { 1.00f, 1.0f, 1.00f, 0.f, 0.f, FLinearColor(1.22f, 1.20f, 1.15f) };
		}
	}
}

AJinnistanWeather::AJinnistanWeather()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RainCurtain = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RainCurtain"));
	RainCurtain->SetupAttachment(RootComponent);
	RainCurtain->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RainCurtain->SetCastShadow(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Cyl.Succeeded()) RainCurtain->SetStaticMesh(Cyl.Object);
	RainCurtain->SetWorldScale3D(FVector(60.f, 60.f, 40.f));   // 60 m wide, 40 m tall around the camera
	RainCurtain->SetVisibility(false);
}

void AJinnistanWeather::BeginPlay()
{
	Super::BeginPlay();
	// assets made by tools/unreal/weather_setup.py (loaded here, not in the constructor, so the class
	// loads fine before they exist)
	Weather = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Jinnistan/Materials/MPC_Weather.MPC_Weather"));
	if (UMaterialInterface* RainMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Jinnistan/Materials/M_Rain.M_Rain")))
	{
		RainCurtain->SetMaterial(0, RainMat);
	}
	bRaining = (Preset == EJinnWeather::Rain);
	FindScene();
}

void AJinnistanWeather::FindScene()
{
	for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
	{
		const ULightComponent* LC = It->GetLightComponent();
		if (LC && LC->IsUsedAsAtmosphereSunLight()) { Sun = *It; break; }
		if (!Sun) Sun = *It;
	}
	TActorIterator<AExponentialHeightFog> FogIt(GetWorld());
	if (FogIt) Fog = *FogIt;
	TActorIterator<ASkyLight> SkyIt(GetWorld());
	if (SkyIt) Sky = *SkyIt;
	if (Fog) BaseFogDensity = Fog->GetComponent()->FogDensity;
	if (Sun && Sun->GetLightComponent()) BaseSunIntensity = Sun->GetLightComponent()->Intensity;
	if (Sky && Sky->GetLightComponent()) BaseSkyIntensity = Sky->GetLightComponent()->Intensity;
}

void AJinnistanWeather::ToggleRain()
{
	Preset = (Preset == EJinnWeather::Rain) ? EJinnWeather::Clear : EJinnWeather::Rain;
	bRaining = (Preset == EJinnWeather::Rain);
}

void AJinnistanWeather::CycleWeather()
{
	const uint8 N = (uint8)EJinnWeather::DustStorm + 1;
	Preset = (EJinnWeather)(((uint8)Preset + 1) % N);
	bRaining = (Preset == EJinnWeather::Rain);
}

FString AJinnistanWeather::PresetName() const
{
	switch (Preset)
	{
	case EJinnWeather::Cloudy:    return TEXT("Cloudy");
	case EJinnWeather::Overcast:  return TEXT("Overcast");
	case EJinnWeather::Rain:      return TEXT("Rain");
	case EJinnWeather::DustStorm: return TEXT("Dust storm");
	default:                      return TEXT("Clear");
	}
}

void AJinnistanWeather::CycleTimeScale()
{
	TimeScale = TimeScale < 0.5f ? 1.f : (TimeScale < 2.f ? 30.f : 0.f);
}

void AJinnistanWeather::ApplySun(float Elevation, float Azimuth, float NightK)
{
	if (!Sun) return;
	auto* L = Cast<UDirectionalLightComponent>(Sun->GetLightComponent());
	if (!L) return;
	// at night the same light becomes a dim, cool moon high in the sky so streets stay readable
	const bool bMoon = NightK > 0.5f;
	const float Pitch = bMoon ? -55.f : -FMath::Max(Elevation, -10.f);
	const float Yaw = bMoon ? Azimuth + 180.f : Azimuth;
	Sun->SetActorRotation(FRotator(Pitch, Yaw, 0.f));
	const float Horizon = FMath::SmoothStep(-2.f, 8.f, Elevation);           // warm, weak light at the horizon
	float Intensity = bMoon ? 4.f : BaseSunIntensity * CurSunMul * FMath::Max(Horizon, 0.05f);
	float Temp = bMoon ? 8500.f : FMath::Lerp(3400.f, 6000.f, FMath::SmoothStep(0.f, 35.f, Elevation));
	// lightning: a brief, bright, cool flash added on top of whatever the sun is doing
	if (Flash > 0.01f)
	{
		Intensity += Flash * 130000.f;
		Temp = FMath::Lerp(Temp, 7200.f, Flash);
	}
	L->SetIntensity(Intensity);
	L->SetTemperature(Temp);
}

void AJinnistanWeather::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Sun) FindScene();

	// clock
	const float HoursPerSecond = 24.f / FMath::Max(DayLengthMinutes * 60.f, 1.f);
	TimeOfDay = FMath::Fmod(TimeOfDay + DeltaSeconds * HoursPerSecond * TimeScale + 24.f, 24.f);

	// sun path: rises in the east at 6, highest in the south at 12, sets in the west at 18 (azimuth from north)
	const float DayPhase = (TimeOfDay - 6.f) / 12.f;                            // 0..1 during the day
	const float Elevation = FMath::Sin(DayPhase * PI) * NoonElevation;         // < 0 at night
	const float Azimuth = 90.f + DayPhase * 180.f;
	const float NightK = 1.f - FMath::SmoothStep(-6.f, 4.f, Elevation);         // street / window lights fade in at dusk

	// ease the "look" of the level toward the current preset (smooth weather transitions)
	const FPresetLook T = LookFor(Preset);
	CurSunMul = FMath::FInterpTo(CurSunMul, T.SunMul, DeltaSeconds, 0.9f);
	CurFogMul = FMath::FInterpTo(CurFogMul, T.FogMul, DeltaSeconds, 0.9f);
	CurSkyMul = FMath::FInterpTo(CurSkyMul, T.SkyMul, DeltaSeconds, 0.9f);
	CurFogColor += (T.FogColor - CurFogColor) * FMath::Clamp(DeltaSeconds * 0.9f, 0.f, 1.f);

	// rain + dust ease in/out; wetness rises with rain and dries over game hours
	Rain = FMath::FInterpTo(Rain, T.RainT, DeltaSeconds, 0.35f);
	Dust = FMath::FInterpTo(Dust, T.DustT, DeltaSeconds, 0.35f);
	const float DryPerSecond = HoursPerSecond * FMath::Max(TimeScale, 0.f) / 3.f;   // ~3 game hours to dry
	Wetness = Rain > Wetness ? FMath::FInterpTo(Wetness, Rain, DeltaSeconds, 0.2f) : FMath::Max(Rain, Wetness - DeltaSeconds * DryPerSecond);

	// lightning while it is raining hard
	if (Rain > 0.6f)
	{
		FlashCooldown -= DeltaSeconds;
		if (FlashCooldown <= 0.f) { Flash = 1.f; FlashCooldown = FMath::FRandRange(3.5f, 11.f); }
	}
	Flash = FMath::FInterpTo(Flash, 0.f, DeltaSeconds, 7.f);

	ApplySun(Elevation, Azimuth, NightK);
	if (Fog)
	{
		UExponentialHeightFogComponent* FC = Fog->GetComponent();
		FC->SetFogDensity(bSuspendHaze ? BaseFogDensity * 0.12f : BaseFogDensity * CurFogMul);
		FC->SetFogInscatteringColor(CurFogColor);
	}
	if (Sky && Sky->GetLightComponent())
	{
		Sky->GetLightComponent()->SetIntensity(BaseSkyIntensity * CurSkyMul + Flash * 2.0f);
	}
	if (Weather)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weather, TEXT("Night"), NightK);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weather, TEXT("Rain"), Rain);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weather, TEXT("Wetness"), Wetness);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weather, TEXT("Dust"), Dust);
	}

	// rain curtain follows the camera
	if (RainCurtain)
	{
		RainCurtain->SetVisibility(Rain > 0.02f);
		if (APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0))
		{
			RainCurtain->SetWorldLocation(Cam->GetCameraLocation() - FVector(0, 0, 1500.f));
		}
	}
}
