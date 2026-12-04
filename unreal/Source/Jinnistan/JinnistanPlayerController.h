#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "WorldPartition/WorldPartitionStreamingSource.h"
#include "Containers/Ticker.h"
#include "Styling/SlateBrush.h"
#include "JinnistanPlayerController.generated.h"

class UInputMappingContext;
class ACameraActor;
class SWidget;
class SImage;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;

/**
 * Jinnistan player: walk Karachi, E = get in / out of a car, Esc = menu, M = 3D map (click to travel),
 * T = time speed, Y = rain, P = quality. Falling out of the world puts you back at your last safe spot.
 * Streams the city around what the player can see (World Partition streaming source shapes).
 */
UCLASS()
class JINNISTAN_API AJinnistanPlayerController : public APlayerController
{
	GENERATED_BODY()
public:
	AJinnistanPlayerController();

	/** How close (cm) the character must be to a car to get in. */
	UPROPERTY(EditAnywhere, Category = "Jinnistan")
	float EnterDistance = 500.f;

	virtual void Tick(float DeltaSeconds) override;

	// 3D map (used by its on-screen buttons and mouse layer)
	void ToggleMap();
	void MapClick();
	void MapZoom(float Dir);
	void MapDrag(const FVector2D& Delta);
	void MapSetView(const FVector2D& Centre, float Height);

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	// driving
	void ToggleVehicle();
	void ToggleHeli();
	void SpawnCar();
	void SpawnBike();
	void ExitBike();
	void UseContexts(bool bDriving);
	APawn* FindNearestVehicle() const;
	// quality / weather
	void CycleQuality();
	void ApplyQuality(int32 Level);
	void ToggleRayTracing();
	void ApplyRayTracing(bool On);
	void ToggleRain();
	void CycleWeather();
	void CycleTime();
	void SetHour(float Hour);
	class AJinnistanWeather* Weather() const;
	// safety
	void Respawn();
	void TravelTo(const FVector2D& XY);
	void PlacePawnAt(const FVector& Where);
	// menu
	void ToggleMenu();
	void OpenMenu();
	void CloseMenu();
	// minimap (top-down scene capture shown in the corner)
	void BuildMiniMap();
	void UpdateMiniMap(float Dt);
	void ToggleMiniMap();
	// map
	void MapZoomIn() { MapZoom(-1.f); }
	void MapZoomOut() { MapZoom(1.f); }

	UPROPERTY() TObjectPtr<APawn> OnFoot;
	UPROPERTY() TObjectPtr<ACameraActor> MapCamera;
	UPROPERTY() TObjectPtr<UInputMappingContext> WalkContext;
	UPROPERTY() TObjectPtr<UInputMappingContext> LookContext;
	UPROPERTY() TObjectPtr<UInputMappingContext> DriveContext;
	UPROPERTY() TObjectPtr<UInputMappingContext> DriveLookContext;

	// flat picture of the whole city shown in the zoomed-out map (tools/hero/map_underlay.py): World Partition
	// cannot stream every district in, so from high up only the always-loaded roads used to show
	UPROPERTY() TObjectPtr<AActor> MapUnderlay;
	void UpdateMapUnderlay();
	UPROPERTY() TObjectPtr<AActor> MiniRig;
	UPROPERTY() TObjectPtr<USceneCaptureComponent2D> MiniCap;
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> MiniRT;
	TSharedPtr<SWidget> MiniMap;
	TSharedPtr<SWidget> MapLayer;
	TArray<FStreamingSourceShape> WalkShapes;
	void MapStreaming();
	void MapClearAir(bool bClear);
	void BuildMapLayer();
	TSharedPtr<SImage> MiniImage;
	TSharedPtr<class STextBlock> MiniNorth;
	FSlateBrush MiniBrush;
	float MiniTimer = 0.f;
	bool bMiniMapOn = true;
	TSharedPtr<SWidget> Menu;
	int32 Quality = 1;          // 0 low, 1 medium (MacBook Air default), 2 high, 3 ultra
	bool bRayTracing = false;   // ray tracing OFF by default; the pause menu turns it on
	bool bMap = false;
	float MapHeight = 120000.f; // 1.2 km above the city
	FVector LastSafe = FVector::ZeroVector;
	FVector PendingWhere = FVector::ZeroVector; // travel target whose ground has not streamed in yet
	float PendingWait = -1.f;                   // seconds waited for it; < 0 = not waiting
	float SafeTimer = 0.f;
	float ValleyTimer = 0.f;   // checks that you are not stuck under the valley ground
	// front end (JinnistanFrontEnd.cpp): logo, main menu, intro videos, developer menu, save spot
	bool WantsFrontEnd() const;
	void StartFrontEnd();
	void ShowMainMenu();
	void ShowCredits();
	void ShowDeveloper();
	void FrontShow(TSharedRef<SWidget> W);
	void FrontClose();
	void FrontContinue();
	void FrontNewGame();
	bool IntroTick(float Dt);
	void FrontTickGame(float Dt);
	bool MountParkedBike();
	TArray<TPair<FString, FVector2D>> PlaceList() const;
	class UTexture2D* FrontPicture(const TCHAR* File);
	TSharedPtr<SWidget> Front;
	FTSTicker::FDelegateHandle FrontTicker;
	FSlateBrush LogoBrush, MenuBrush, IntroBrush;
	UPROPERTY() TArray<TObjectPtr<UObject>> FrontKeep;
	UPROPERTY() TObjectPtr<class UMediaPlayer> IntroPlayer;
	UPROPERTY() TObjectPtr<class UMediaTexture> IntroTexture;
	UPROPERTY() TObjectPtr<class UMediaSoundComponent> IntroSound;
	int32 IntroStage = 0;
	float IntroClock = 0.f, SaveClock = 0.f;
	int32 DevVehicle = 0;      // 1 car, 2 bike, 3 helicopter, 4 park a bike beside you (New Game)
	float TestClock = 0.f, PerfTime = 0.f;
	int32 ShotsTaken = 0;       // -JinnShot=<s>: three screenshots, <s>, <s>+8 and <s>+16 seconds after start
	int32 PerfFrames = 0;
	bool bTestPlaced = false;
};
