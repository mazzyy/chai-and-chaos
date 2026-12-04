#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "JinnistanWeather.generated.h"

class UMaterialParameterCollection;
class UStaticMeshComponent;

/** Weather presets, cycled with the G key (clear -> cloudy -> overcast -> rain -> dust storm). */
UENUM(BlueprintType)
enum class EJinnWeather : uint8
{
	Clear       UMETA(DisplayName = "Clear"),
	Cloudy      UMETA(DisplayName = "Cloudy"),
	Overcast    UMETA(DisplayName = "Overcast"),
	Rain        UMETA(DisplayName = "Rain"),
	DustStorm   UMETA(DisplayName = "Dust storm")
};

/**
 * Time of day + weather for the whole level (one instance, placed by tools/unreal/weather_setup.py).
 * Moves the sun, drives MPC_Weather (Night, Rain, Wetness, Dust) that the facade, sign and road
 * materials read, blends between weather presets (sun strength, haze colour + density, rain, dust),
 * fires lightning flashes in heavy rain, and carries a rain curtain around the camera.
 */
UCLASS()
class JINNISTAN_API AJinnistanWeather : public AActor
{
	GENERATED_BODY()
public:
	AJinnistanWeather();

	/** Hour of the day, 0..24 (6 = sunrise, 18 = sunset). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather", meta = (ClampMin = "0", ClampMax = "24"))
	float TimeOfDay = 16.5f;

	/** Real minutes for one full game day (GTA-style: 48). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float DayLengthMinutes = 48.f;

	/** Multiplies the clock (T key cycles 1x / 30x / 0x). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float TimeScale = 1.f;

	/** Raining? Kept in sync with Preset (true iff Preset == Rain) so existing UI/HUD still reads it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	bool bRaining = false;

	/** Current weather preset. Y toggles rain; G cycles clear -> cloudy -> overcast -> rain -> dust. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	EJinnWeather Preset = EJinnWeather::Clear;

	/** Highest sun elevation at noon (Karachi ~ 24.9 N: about 65 degrees in winter, 88 in summer). */
	UPROPERTY(EditAnywhere, Category = "Weather")
	float NoonElevation = 62.f;

	/** When true (set by the 3D map), the haze/fog is dropped so the city reads crisply from above. */
	UPROPERTY(BlueprintReadWrite, Category = "Weather")
	bool bSuspendHaze = false;

	UFUNCTION(BlueprintCallable, Category = "Weather") void ToggleRain();
	UFUNCTION(BlueprintCallable, Category = "Weather") void CycleWeather();
	UFUNCTION(BlueprintCallable, Category = "Weather") void CycleTimeScale();
	/** Short human-readable name of the current preset, for the on-screen toast. */
	FString PresetName() const;

	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void BeginPlay() override;

private:
	void FindScene();
	void ApplySun(float Elevation, float Azimuth, float NightK);

	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Weather;
	UPROPERTY() TObjectPtr<class ADirectionalLight> Sun;
	UPROPERTY() TObjectPtr<class AExponentialHeightFog> Fog;
	UPROPERTY() TObjectPtr<class ASkyLight> Sky;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RainCurtain;

	float Rain = 0.f;      // 0..1, eased towards the Rain preset
	float Wetness = 0.f;   // follows rain up quickly, dries slowly
	float Dust = 0.f;      // 0..1, eased towards the DustStorm preset
	float BaseFogDensity = 0.011f;
	float BaseSunIntensity = 10.f;
	float BaseSkyIntensity = 1.f;

	// blended "look" of the current preset (eased each tick towards the target preset's values)
	float CurSunMul = 1.f;
	float CurFogMul = 1.f;
	float CurSkyMul = 1.f;
	FLinearColor CurFogColor = FLinearColor(1.22f, 1.20f, 1.15f, 1.f);   // starts at the Clear preset (no fade-in at launch)

	// lightning in heavy rain: a bright, fast-decaying flash on the sun + sky
	float Flash = 0.f;
	float FlashCooldown = 6.f;
};
