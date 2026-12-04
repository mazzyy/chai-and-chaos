#include "JinnistanPlayerController.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Widgets/Images/SImage.h"
#include "ChaosVehicleMovementComponent.h"
#include "Components/PrimitiveComponent.h"
#include "DrawDebugHelpers.h"
#include "EngineUtils.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerStart.h"
#include "InputMappingContext.h"
#include "JinnistanGrass.h"
#include "JinnistanCrowd.h"
#include "Engine/StaticMesh.h"
#include "UnrealClient.h"
#include "JinnistanHeli.h"
#include "JinnistanBike.h"
#include "JinnistanWeather.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "WorldPartition/WorldPartitionStreamingSource.h"

namespace
{
	struct FPlace { const TCHAR* Name; FVector2D XY; };
	// Unreal cm (east = +X, south = +Y), from the OSM calibration frame
	const FPlace Places[] = {
		// NOTE: coords updated for the compacted map (districts were pulled together ~43%). Each point is the
		// original place run through the same per-district compaction offset, so fast travel lands correctly.
		{ TEXT("Saddar"), FVector2D(-200640.f, -143630.f) },
		{ TEXT("Empress Market"), FVector2D(-143866.f, -209606.f) },
		{ TEXT("Burns Road"), FVector2D(-291192.f, -152346.f) },
		{ TEXT("Mazar-e-Quaid"), FVector2D(-99221.f, -454220.f) },
		{ TEXT("Jamshed Quarters"), FVector2D(-107830.f, -461830.f) },
		{ TEXT("Clifton"), FVector2D(-191620.f, 227130.f) },
		{ TEXT("Sea View"), FVector2D(-58020.f, 657410.f) },
		{ TEXT("Airport"), FVector2D(544340.f, -350650.f) },
		// forest valley 4 km north of the city (tools/city/valley_*.py): on the lake path by the long jetty
		{ TEXT("Green Valley"), FVector2D(225000.f, -1341400.f) },
	};
	struct FMapLabel { const TCHAR* Name; float X, Y; int32 Type; };   // Type 0/1 = place, 2 = street
	const FMapLabel GMapLabels[] = {
#include "JinnistanLabels.inc"
	};
	constexpr float MiniOverscan = 1.42f;  // sqrt(2): the rotated square still covers the whole frame
	constexpr float MapPitch = 70.f;   // degrees the map camera looks down
	constexpr float FallLimitZ = -3000.f; // 30 m below the street: you fell out of the world

	void Say(const FString& Msg, const FColor& Color = FColor::Yellow)
	{
		if (GEngine) GEngine->AddOnScreenDebugMessage(-1, 3.f, Color, Msg);
	}
}

/** Transparent layer over the 3D map: mouse wheel zooms, left click travels, right drag moves. */
class SJinnMapLayer : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SJinnMapLayer) {}
		SLATE_DEFAULT_SLOT(FArguments, Content)
	SLATE_END_ARGS()
	void Construct(const FArguments& A, AJinnistanPlayerController* InPC) { PC = InPC; ChildSlot[A._Content.Widget]; }
	virtual FReply OnMouseWheel(const FGeometry&, const FPointerEvent& E) override
	{
		if (PC.IsValid()) PC->MapZoom(E.GetWheelDelta() > 0.f ? -1.f : 1.f);
		return FReply::Handled();
	}
	virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent& E) override
	{
		if (E.GetEffectingButton() == EKeys::LeftMouseButton && PC.IsValid()) { PC->MapClick(); return FReply::Handled(); }
		if (E.GetEffectingButton() == EKeys::RightMouseButton) { bDrag = true; return FReply::Handled().CaptureMouse(SharedThis(this)); }
		return FReply::Unhandled();
	}
	virtual FReply OnMouseButtonUp(const FGeometry&, const FPointerEvent&) override { bDrag = false; return FReply::Handled().ReleaseMouseCapture(); }
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override
	{
		if (bDrag && PC.IsValid()) PC->MapDrag(E.GetCursorDelta() / FMath::Max(1.f, G.GetAbsoluteSize().Y));
		return FReply::Unhandled();
	}
private:
	TWeakObjectPtr<AJinnistanPlayerController> PC;
	bool bDrag = false;
};

AJinnistanPlayerController::AJinnistanPlayerController()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = false;
	HitResultTraceDistance = 5000000.f; // the map camera is kilometres up
	// World Partition streams what the player can see: a small circle all around (turning round is instant)
	// plus a 140-degree cone ~1.3 km deep in the camera's direction. Cells behind you unload.
	bEnableStreamingSource = true;
	FStreamingSourceShape Near;
	Near.bUseGridLoadingRange = false;
	Near.Radius = 30000.f;                  // 300 m
	FStreamingSourceShape Ahead;
	Ahead.bUseGridLoadingRange = true;
	Ahead.LoadingRangeScale = 5.f;          // grid range 256 m x 5
	Ahead.bIsSector = true;
	Ahead.SectorAngle = 140.f;
	StreamingSourceShapes = { Near, Ahead };
}

void AJinnistanPlayerController::BeginPlay()
{
	Super::BeginPlay();
	WalkContext = LoadObject<UInputMappingContext>(nullptr, TEXT("/Game/Input/IMC_Default.IMC_Default"));
	LookContext = LoadObject<UInputMappingContext>(nullptr, TEXT("/Game/Input/IMC_MouseLook.IMC_MouseLook"));
	DriveContext = LoadObject<UInputMappingContext>(nullptr, TEXT("/Game/VehicleTemplate/Input/IMC_Vehicle_Default.IMC_Vehicle_Default"));
	DriveLookContext = LoadObject<UInputMappingContext>(nullptr, TEXT("/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook"));
	UseContexts(false);
	ApplyQuality(Quality);
	BuildMiniMap();
	if (IsLocalController()) GetWorld()->SpawnActor<AJinnistanGrass>();
	if (IsLocalController()) GetWorld()->SpawnActor<AJinnistanCrowd>();   // Burns Road street people, only while near
	if (IsLocalController() && WantsFrontEnd()) StartFrontEnd();           // logo + main menu (JinnistanFrontEnd.cpp)
	if (const APawn* P = GetPawn()) LastSafe = P->GetActorLocation();
	Say(TEXT("Esc = menu   M = 3D map (click to travel)   E = car   H = helicopter   T = time   Y = rain   P = quality"), FColor::White);
}

void AJinnistanPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
	CloseMenu();
	if (MiniMap.IsValid() && GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(MiniMap.ToSharedRef());
	if (MapLayer.IsValid() && GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(MapLayer.ToSharedRef());
	Super::EndPlay(Reason);
}

// ---------------------------------------------------------------- quality

void AJinnistanPlayerController::ApplyQuality(int32 Level)
{
	// tuned for an M4 MacBook Air. Low/Medium drop the costly GPU features (virtual shadow maps,
	// Lumen reflections, volumetric fog); High keeps the full look; Ultra adds draw distance and detail
	// ("more depth"). Ray tracing is a separate toggle, off by default.
	static const TCHAR* Common[] = {
		TEXT("r.AntiAliasingMethod 4"), TEXT("t.MaxFPS 60"), TEXT("r.MotionBlurQuality 0"),
		TEXT("r.VolumetricFog.GridPixelSize 16"), TEXT("r.VolumetricCloud.ViewRaySampleMaxCount 48"),
		TEXT("r.Lumen.Reflections.DownsampleFactor 2") };
	for (const TCHAR* Cmd : Common) ConsoleCommand(Cmd);
	Level = FMath::Clamp(Level, 0, 3);
	const int32 Sg = FMath::Min(Level + 1, 4);
	const FString Groups[] = { TEXT("sg.ShadowQuality"), TEXT("sg.GlobalIlluminationQuality"), TEXT("sg.ReflectionQuality"),
		TEXT("sg.PostProcessQuality"), TEXT("sg.EffectsQuality"), TEXT("sg.ViewDistanceQuality"), TEXT("sg.ShadingQuality"),
		TEXT("sg.FoliageQuality") };
	for (const FString& G : Groups) ConsoleCommand(FString::Printf(TEXT("%s %d"), *G, Sg));
	const bool bRich = Level >= 2;   // High or Ultra
	const bool bUltra = Level == 3;
	static const int32 Screen[] = { 50, 60, 80, 100 };
	static const int32 Cascades[] = { 1, 2, 4, 5 };
	static const TCHAR* ShadowDist[] = { TEXT("0.5"), TEXT("0.7"), TEXT("1.0"), TEXT("1.5") };
	static const TCHAR* ViewDist[] = { TEXT("0.7"), TEXT("1.0"), TEXT("1.2"), TEXT("1.7") };   // draw distance = depth
	static const TCHAR* FoliageDist[] = { TEXT("0.5"), TEXT("0.6"), TEXT("0.9"), TEXT("1.4") };
	ConsoleCommand(FString::Printf(TEXT("r.ScreenPercentage %d"), Screen[Level]));
	ConsoleCommand(FString::Printf(TEXT("r.Shadow.Virtual.Enable %d"), bRich ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.Shadow.CSM.MaxCascades %d"), Cascades[Level]));
	ConsoleCommand(FString::Printf(TEXT("r.Shadow.DistanceScale %s"), ShadowDist[Level]));
	ConsoleCommand(FString::Printf(TEXT("r.ViewDistanceScale %s"), ViewDist[Level]));
	ConsoleCommand(FString::Printf(TEXT("foliage.LODDistanceScale %s"), FoliageDist[Level]));
	ConsoleCommand(FString::Printf(TEXT("r.Lumen.Reflections.Allow %d"), bRich ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.SSR.Quality %d"), Level == 0 ? 0 : 2));
	ConsoleCommand(FString::Printf(TEXT("r.VolumetricFog %d"), bRich ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.VolumetricCloud %d"), Level == 0 ? 0 : 1));
	// measured on the M4 Air (Dec 2026): cloud shadows alone cost 41 ms a frame
	ConsoleCommand(FString::Printf(TEXT("r.VolumetricCloud.ShadowMap %d"), bUltra ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.DistanceFieldShadowing %d"), bRich ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.Shadow.MaxCSMResolution %d"), bRich ? 2048 : 1024));
	ConsoleCommand(FString::Printf(TEXT("r.Shadow.RadiusThreshold %s"), bRich ? TEXT("0.02") : TEXT("0.06")));
	ConsoleCommand(FString::Printf(TEXT("r.Lumen.ScreenProbeGather.DownsampleFactor %d"), bRich ? 16 : 32));
	ConsoleCommand(FString::Printf(TEXT("r.BloomQuality %d"), bRich ? 5 : 2));
	ConsoleCommand(TEXT("r.DepthOfFieldQuality 0"));
	ConsoleCommand(TEXT("r.LensFlareQuality 0"));
	ConsoleCommand(FString::Printf(TEXT("r.TSR.History.ScreenPercentage %d"), bRich ? 200 : 100));
	ApplyRayTracing(bRayTracing);   // keep the ray-tracing choice across quality changes
	static const TCHAR* Names[] = { TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Ultra") };
	Say(FString::Printf(TEXT("Quality: %s%s  (P to change)"), Names[Level], bUltra ? TEXT(" - more depth") : TEXT("")));
}

void AJinnistanPlayerController::ApplyRayTracing(bool On)
{
	bRayTracing = On;
	// Lumen hardware ray tracing (Metal SM6 / Apple Silicon) plus RT reflections and shadows.
	ConsoleCommand(FString::Printf(TEXT("r.Lumen.HardwareRayTracing %d"), On ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.Lumen.HardwareRayTracing.LightingMode %d"), On ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.Lumen.Reflections.HardwareRayTracing %d"), On ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.RayTracing.Reflections %d"), On ? 1 : 0));
	ConsoleCommand(FString::Printf(TEXT("r.RayTracing.Shadows %d"), On ? 1 : 0));
	if (GEngine) GEngine->AddOnScreenDebugMessage(-1, 3.f, On ? FColor::Green : FColor::Yellow,
		On ? TEXT("Ray tracing: ON (needs a capable GPU; costs fps)") : TEXT("Ray tracing: off"));
}

void AJinnistanPlayerController::ToggleRayTracing() { ApplyRayTracing(!bRayTracing); }

void AJinnistanPlayerController::CycleQuality()
{
	Quality = (Quality + 1) % 4;
	ApplyQuality(Quality);
}

// ---------------------------------------------------------------- input

void AJinnistanPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	InputComponent->BindKey(EKeys::E, IE_Pressed, this, &AJinnistanPlayerController::ToggleVehicle);
	InputComponent->BindKey(EKeys::H, IE_Pressed, this, &AJinnistanPlayerController::ToggleHeli);
	InputComponent->BindKey(EKeys::Gamepad_FaceButton_Top, IE_Pressed, this, &AJinnistanPlayerController::ToggleVehicle);
	InputComponent->BindKey(EKeys::Y, IE_Pressed, this, &AJinnistanPlayerController::ToggleRain);
	InputComponent->BindKey(EKeys::G, IE_Pressed, this, &AJinnistanPlayerController::CycleWeather);
	InputComponent->BindKey(EKeys::T, IE_Pressed, this, &AJinnistanPlayerController::CycleTime);
	InputComponent->BindKey(EKeys::P, IE_Pressed, this, &AJinnistanPlayerController::CycleQuality);
	InputComponent->BindKey(EKeys::BackSpace, IE_Pressed, this, &AJinnistanPlayerController::Respawn);
	InputComponent->BindKey(EKeys::M, IE_Pressed, this, &AJinnistanPlayerController::ToggleMap);
	InputComponent->BindKey(EKeys::N, IE_Pressed, this, &AJinnistanPlayerController::ToggleMiniMap);
	InputComponent->BindKey(EKeys::Escape, IE_Pressed, this, &AJinnistanPlayerController::ToggleMenu).bExecuteWhenPaused = true;
	InputComponent->BindKey(EKeys::Gamepad_Special_Right, IE_Pressed, this, &AJinnistanPlayerController::ToggleMenu).bExecuteWhenPaused = true;
	InputComponent->BindKey(EKeys::MouseScrollUp, IE_Pressed, this, &AJinnistanPlayerController::MapZoomIn).bConsumeInput = false;
	InputComponent->BindKey(EKeys::MouseScrollDown, IE_Pressed, this, &AJinnistanPlayerController::MapZoomOut).bConsumeInput = false;
}

void AJinnistanPlayerController::UseContexts(bool bDriving)
{
	if (!IsLocalController()) return;
	auto* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
	if (!Sub) return;
	Sub->ClearAllMappings();
	if (bMap || Menu.IsValid()) return; // no walking / looking while the map or menu is up
	UInputMappingContext* A = bDriving ? DriveContext : WalkContext;
	UInputMappingContext* B = bDriving ? DriveLookContext : LookContext;
	if (A) Sub->AddMappingContext(A, 0);
	if (B) Sub->AddMappingContext(B, 1);
}

// ---------------------------------------------------------------- driving

APawn* AJinnistanPlayerController::FindNearestVehicle() const
{
	const APawn* Me = GetPawn();
	if (!Me) return nullptr;
	APawn* Best = nullptr;
	float BestD = EnterDistance;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		APawn* P = *It;
		if (P == Me || !P->FindComponentByClass<UChaosVehicleMovementComponent>()) continue;
		const float D = FVector::Dist(P->GetActorLocation(), Me->GetActorLocation());
		if (D < BestD) { BestD = D; Best = P; }
	}
	return Best;
}

void AJinnistanPlayerController::ToggleVehicle()
{
	if (bMap || Menu.IsValid()) return;
	APawn* Current = GetPawn();
	if (!Current) return;
	if (Cast<AJinnistanHeli>(Current)) { ToggleHeli(); return; }   // E in the helicopter = land
	if (Cast<AJinnistanBike>(Current)) { ExitBike(); return; }     // E on the bike = get off
	if (!OnFoot && MountParkedBike()) return;                     // E next to a parked bike = ride it
	if (!OnFoot)
	{
		APawn* Car = FindNearestVehicle();
		if (!Car) return;
		OnFoot = Current;
		OnFoot->SetActorHiddenInGame(true);
		OnFoot->SetActorEnableCollision(false);
		if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->DisableMovement();
		Possess(Car);
		UseContexts(true);
		return;
	}
	// get out on the driver's side (left), a little above the road
	APawn* Car = Current;
	const FVector Out = Car->GetActorLocation() - Car->GetActorRightVector() * 250.f + FVector(0, 0, 120.f);
	OnFoot->TeleportTo(Out, FRotator(0.f, Car->GetActorRotation().Yaw, 0.f));
	OnFoot->SetActorHiddenInGame(false);
	OnFoot->SetActorEnableCollision(true);
	if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	if (auto* Move = Car->FindComponentByClass<UChaosVehicleMovementComponent>())
	{
		Move->SetThrottleInput(0.f);
		Move->SetHandbrakeInput(true);
	}
	Possess(OnFoot);
	OnFoot = nullptr;
	UseContexts(false);
}

// ---------------------------------------------------------------- helicopter (H): look at the city from above

void AJinnistanPlayerController::ToggleHeli()
{
	if (bMap || Menu.IsValid()) return;
	APawn* Current = GetPawn();
	if (!Current) return;
	if (AJinnistanHeli* H = Cast<AJinnistanHeli>(Current))
	{
		// land: put the walker on whatever is straight below (street, roof or flyover)
		FCollisionQueryParams Q; Q.AddIgnoredActor(H);
		if (OnFoot) Q.AddIgnoredActor(OnFoot);
		const FVector From = H->GetActorLocation();
		FHitResult Hit;
		FVector Out = From;
		if (GetWorld()->LineTraceSingleByChannel(Hit, From, From - FVector(0.f, 0.f, 500000.f), ECC_Visibility, Q))
			Out = Hit.ImpactPoint + FVector(0.f, 0.f, 120.f);
		if (OnFoot)
		{
			OnFoot->TeleportTo(Out, FRotator(0.f, H->GetActorRotation().Yaw, 0.f));
			OnFoot->SetActorHiddenInGame(false);
			OnFoot->SetActorEnableCollision(true);
			if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
			Possess(OnFoot);
			OnFoot = nullptr;
		}
		H->Destroy();
		UseContexts(false);
		return;
	}
	if (Cast<AJinnistanBike>(Current)) { ExitBike(); Current = GetPawn(); if (!Current) return; }
	if (OnFoot) { Say(TEXT("Get out of the car first (E)"), FColor::Yellow); return; }
	OnFoot = Current;
	OnFoot->SetActorHiddenInGame(true);
	OnFoot->SetActorEnableCollision(false);
	if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->DisableMovement();
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	const float Yaw = Current->GetActorRotation().Yaw;
	AJinnistanHeli* H = GetWorld()->SpawnActor<AJinnistanHeli>(Current->GetActorLocation() + FVector(0.f, 0.f, 1500.f), FRotator(0.f, Yaw, 0.f), SP);
	if (!H)
	{
		OnFoot->SetActorHiddenInGame(false); OnFoot->SetActorEnableCollision(true);
		if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		OnFoot = nullptr;
		return;
	}
	Possess(H);
	SetControlRotation(FRotator(-18.f, Yaw, 0.f));
	UseContexts(true);
	Say(TEXT("HELICOPTER: W/S fly   A/D turn   Space up   Ctrl down   Shift fast   H = land"), FColor::Cyan);
}

// menu "Car": a car appears beside you and you get in
void AJinnistanPlayerController::SpawnCar()
{
	if (bMap || Menu.IsValid()) return;
	if (Cast<AJinnistanHeli>(GetPawn())) ToggleHeli();          // land first
	if (Cast<AJinnistanBike>(GetPawn())) ExitBike();
	APawn* Me = GetPawn();
	if (!Me || OnFoot) return;                                   // already in a car
	UClass* Cls = nullptr;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
		if (*It != Me && It->FindComponentByClass<UChaosVehicleMovementComponent>()) { Cls = It->GetClass(); break; }
	if (!Cls) Cls = LoadClass<APawn>(nullptr, TEXT("/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar.BP_VehicleAdvSportsCar_C"));
	if (!Cls) { Say(TEXT("No car available here"), FColor::Yellow); return; }
	const FVector Fw = Me->GetActorForwardVector().GetSafeNormal2D();
	FVector At = Me->GetActorLocation() + Fw * 450.f;
	FHitResult Hit;
	FCollisionQueryParams Q; Q.AddIgnoredActor(Me);
	if (GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.f, 0.f, 500.f), At - FVector(0.f, 0.f, 3000.f), ECC_Visibility, Q))
		At = Hit.ImpactPoint + FVector(0.f, 0.f, 90.f);
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	APawn* Car = GetWorld()->SpawnActor<APawn>(Cls, At, FRotator(0.f, Me->GetActorRotation().Yaw, 0.f), SP);
	if (!Car) return;
	OnFoot = Me;
	OnFoot->SetActorHiddenInGame(true);
	OnFoot->SetActorEnableCollision(false);
	if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->DisableMovement();
	Possess(Car);
	UseContexts(true);
	Say(TEXT("CAR: E = get out"), FColor::Cyan);
}

// menu "Bike": a 70cc bike under you
void AJinnistanPlayerController::SpawnBike()
{
	if (bMap || Menu.IsValid()) return;
	if (Cast<AJinnistanHeli>(GetPawn())) ToggleHeli();
	if (Cast<AJinnistanBike>(GetPawn())) return;
	APawn* Me = GetPawn();
	if (!Me || OnFoot) { Say(TEXT("Get out of the car first (E)"), FColor::Yellow); return; }
	FVector At = Me->GetActorLocation();
	FHitResult Hit;
	FCollisionQueryParams Q; Q.AddIgnoredActor(Me);
	if (GetWorld()->LineTraceSingleByChannel(Hit, At, At - FVector(0.f, 0.f, 3000.f), ECC_Visibility, Q)) At = Hit.ImpactPoint + FVector(0.f, 0.f, 95.f);
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	AJinnistanBike* B = GetWorld()->SpawnActor<AJinnistanBike>(At, FRotator(0.f, Me->GetActorRotation().Yaw, 0.f), SP);
	if (!B) return;
	OnFoot = Me;
	OnFoot->SetActorHiddenInGame(true);
	OnFoot->SetActorEnableCollision(false);
	if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->DisableMovement();
	Possess(B);
	UseContexts(true);
	Say(TEXT("BIKE: W go   S brake   A/D steer   Shift faster   E = get off"), FColor::Cyan);
}

void AJinnistanPlayerController::ExitBike()
{
	AJinnistanBike* B = Cast<AJinnistanBike>(GetPawn());
	if (!B || !OnFoot) return;
	const FVector Out = B->GetActorLocation() - B->GetActorRightVector() * 120.f + FVector(0.f, 0.f, 60.f);
	OnFoot->TeleportTo(Out, FRotator(0.f, B->GetActorRotation().Yaw, 0.f));
	OnFoot->SetActorHiddenInGame(false);
	OnFoot->SetActorEnableCollision(true);
	if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	Possess(OnFoot);
	OnFoot = nullptr;
	B->Destroy();
	UseContexts(false);
}

// ---------------------------------------------------------------- weather

AJinnistanWeather* AJinnistanPlayerController::Weather() const
{
	return Cast<AJinnistanWeather>(UGameplayStatics::GetActorOfClass(this, AJinnistanWeather::StaticClass()));
}

void AJinnistanPlayerController::ToggleRain()
{
	if (AJinnistanWeather* W = Weather())
	{
		W->ToggleRain();
		Say(W->bRaining ? TEXT("Rain: on") : TEXT("Rain: off"));
	}
}

void AJinnistanPlayerController::CycleWeather()
{
	if (AJinnistanWeather* W = Weather())
	{
		W->CycleWeather();
		Say(FString::Printf(TEXT("Weather: %s"), *W->PresetName()));
	}
}

void AJinnistanPlayerController::CycleTime()
{
	if (AJinnistanWeather* W = Weather()) W->CycleTimeScale();
}

void AJinnistanPlayerController::SetHour(float Hour)
{
	if (AJinnistanWeather* W = Weather()) W->TimeOfDay = Hour;
}

// ---------------------------------------------------------------- safety: last safe spot, respawn, travel

void AJinnistanPlayerController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	APawn* P = GetPawn();
	if (!P) return;
	UpdateMiniMap(DeltaSeconds);
	FrontTickGame(DeltaSeconds);
	if (PendingWait >= 0.f)
	{
		// travel target still streaming in (PlacePawnAt): retry until there is ground, give up after 20 s
		PendingWait += DeltaSeconds;
		PlacePawnAt(PendingWhere);
		if (PendingWait >= 20.f)
		{
			PendingWait = -1.f;
			if (ACharacter* C = Cast<ACharacter>(P)) C->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
		}
	}

	// testing aids: -JinnPlace="Burns Road" starts you there, -JinnYaw=90 turns you, -JinnPerf logs the frame rate every 5 s
	TestClock += DeltaSeconds;
	if (!bTestPlaced && TestClock > 3.f)
	{
		bTestPlaced = true;
		FString Where;
		float Yaw = 0.f;
		if (FParse::Value(FCommandLine::Get(), TEXT("JinnPlace="), Where))
			for (const FPlace& Pl : Places)
				if (Where == Pl.Name) TravelTo(Pl.XY);
		FString At;                                                       // -JinnAt=X,Y (cm): start anywhere, for checks
		if (FParse::Value(FCommandLine::Get(), TEXT("JinnAt="), At, false))
		{
			FString Xs, Ys;
			if (At.Split(TEXT(","), &Xs, &Ys)) TravelTo(FVector2D(FCString::Atof(*Xs), FCString::Atof(*Ys)));
		}
		if (FParse::Value(FCommandLine::Get(), TEXT("JinnYaw="), Yaw))
		{
			P->SetActorRotation(FRotator(0.f, Yaw, 0.f));
			SetControlRotation(FRotator(-4.f, Yaw, 0.f));
		}
	}
	{
		float ShotAt = 0.f;
		if (ShotsTaken < 3 && FParse::Value(FCommandLine::Get(), TEXT("JinnShot="), ShotAt) && TestClock > ShotAt + ShotsTaken * 8.f)
		{
			FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("jinnshot_%d.png"), ShotsTaken), false, false);
			UE_LOG(LogTemp, Display, TEXT("[jinn-shot] %d at %.0f s"), ShotsTaken, TestClock);
			++ShotsTaken;
		}
	}
	++PerfFrames;
	PerfTime += DeltaSeconds;
	if (PerfTime >= 5.f)
	{
		if (FParse::Param(FCommandLine::Get(), TEXT("JinnPerf")))
			UE_LOG(LogTemp, Display, TEXT("[jinn-perf] %.1f fps (%.1f ms) at %s"), PerfFrames / PerfTime, 1000.f * PerfTime / PerfFrames, *P->GetActorLocation().ToCompactString());
		PerfFrames = 0;
		PerfTime = 0.f;
	}

	if (bMap && MapCamera)
	{
		// WASD / arrows pan the map (W = north), faster when zoomed out
		FVector2D Pan(0.f, 0.f);
		if (IsInputKeyDown(EKeys::W) || IsInputKeyDown(EKeys::Up)) Pan.Y -= 1.f;
		if (IsInputKeyDown(EKeys::S) || IsInputKeyDown(EKeys::Down)) Pan.Y += 1.f;
		if (IsInputKeyDown(EKeys::A) || IsInputKeyDown(EKeys::Left)) Pan.X -= 1.f;
		if (IsInputKeyDown(EKeys::D) || IsInputKeyDown(EKeys::Right)) Pan.X += 1.f;
		const float Speed = MapHeight * (IsInputKeyDown(EKeys::LeftShift) ? 2.5f : 1.f);
		if (!Pan.IsZero())
			MapCamera->AddActorWorldOffset(FVector(Pan.GetSafeNormal() * Speed * DeltaSeconds, 0.f));
		// zoom: the mouse wheel is swallowed by the map's Game-and-UI input mode, so use keys too.
		// R / '+' zoom in, F / '-' zoom out (held = continuous), clamped from a street to the whole city.
		float ZoomDir = 0.f;
		if (IsInputKeyDown(EKeys::R) || IsInputKeyDown(EKeys::Equals) || IsInputKeyDown(EKeys::Add)) ZoomDir = -1.f;
		if (IsInputKeyDown(EKeys::F) || IsInputKeyDown(EKeys::Hyphen) || IsInputKeyDown(EKeys::Subtract)) ZoomDir = 1.f;
		if (ZoomDir != 0.f)
		{
			const float Tan = FMath::Tan(FMath::DegreesToRadians(MapPitch));
			const FVector Foc = MapCamera->GetActorLocation() - FVector(0.f, MapHeight / Tan, MapHeight);
			MapHeight = FMath::Clamp(MapHeight * (1.f + ZoomDir * DeltaSeconds * 1.6f), 4000.f, 2400000.f);
			MapCamera->SetActorLocation(Foc + FVector(0.f, MapHeight / Tan, MapHeight));
			MapStreaming();
		}
		// named landmarks so you can see the city and where to go before you click to travel
		for (const FPlace& Pl : Places)
		{
			const FVector L(Pl.XY.X, Pl.XY.Y, 200.f);
			DrawDebugCylinder(GetWorld(), L, L + FVector(0, 0, MapHeight * 0.12f), MapHeight * 0.0035f, 10, FColor(70, 190, 255), false, -1.f, 0, MapHeight * 0.0006f);
			DrawDebugString(GetWorld(), L + FVector(0, 0, MapHeight * 0.14f), FString(Pl.Name), nullptr, FColor::White, 0.f, true, 1.25f);
		}
		// street & place names near the centre of the view - more of them show as you zoom in
		const float Back = MapHeight / FMath::Tan(FMath::DegreesToRadians(MapPitch));
		const FVector Focus = MapCamera->GetActorLocation() - FVector(0.f, Back, MapHeight);
		const float ShowR = MapHeight * 1.25f;
		for (const FMapLabel& Lb : GMapLabels)
		{
			const float dx = Lb.X - Focus.X, dy = Lb.Y - Focus.Y;
			if (dx * dx + dy * dy > ShowR * ShowR) continue;
			if (Lb.Type == 2 && MapHeight > 250000.f) continue;      // street names only when close
			if (MapHeight > 700000.f) continue;                       // whole city: just the main places
			DrawDebugString(GetWorld(), FVector(Lb.X, Lb.Y, 150.f), FString(Lb.Name), nullptr,
				Lb.Type == 2 ? FColor(205, 205, 210) : FColor(130, 225, 170), 0.f, true, 1.0f);
		}
		// a red pillar marks where you are now
		const FVector Me = P->GetActorLocation();
		DrawDebugCylinder(GetWorld(), Me, Me + FVector(0, 0, MapHeight * 0.3f), MapHeight * 0.006f, 12, FColor::Red, false, -1.f, 0, MapHeight * 0.0022f);
		DrawDebugString(GetWorld(), Me + FVector(0, 0, MapHeight * 0.32f), TEXT("YOU"), nullptr, FColor(255, 230, 90), 0.f, true, 1.4f);
		return;
	}

	const FVector Here = P->GetActorLocation();
	// the valley 4 km north streams in after the flat city ground under it: if its ground (VT_/VR_ terrain tiles)
	// is above you, you arrived or respawned underneath it, so stand on top
	ValleyTimer += DeltaSeconds;
	if (ValleyTimer > 0.5f && FVector2D::Distance(FVector2D(Here), FVector2D(240000.f, -1360000.f)) < 450000.f)
	{
		ValleyTimer = 0.f;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(JinnistanValley), true, P);
		if (GetWorld()->LineTraceSingleByChannel(Hit, Here + FVector(0, 0, 60000.f), Here, ECC_Visibility, Q))
		{
			const UStaticMeshComponent* SM = Cast<UStaticMeshComponent>(Hit.GetComponent());
			const FString N = SM && SM->GetStaticMesh() ? SM->GetStaticMesh()->GetName() : FString();
			if ((N.StartsWith(TEXT("VT_")) || N.StartsWith(TEXT("VR_"))) && Hit.ImpactPoint.Z > Here.Z - 50.f)
				PlacePawnAt(FVector(Here.X, Here.Y, Hit.ImpactPoint.Z));
		}
	}
	if (Here.Z < FallLimitZ)
	{
		Respawn();
		Say(TEXT("You fell out of the city: back to your last safe spot"), FColor::Orange);
		return;
	}
	SafeTimer += DeltaSeconds;
	if (SafeTimer < 1.f) return;
	SafeTimer = 0.f;
	bool bSafe = false;
	if (const ACharacter* C = Cast<ACharacter>(P))
		bSafe = C->GetCharacterMovement() && C->GetCharacterMovement()->IsMovingOnGround();
	else
		bSafe = P->GetActorUpVector().Z > 0.8f && FMath::Abs(P->GetVelocity().Z) < 200.f;
	if (bSafe) LastSafe = Here;
}

void AJinnistanPlayerController::PlacePawnAt(const FVector& Where)
{
	APawn* P = GetPawn();
	if (!P) return;
	// drop onto whatever is below (street, roof, bridge); ground and roads are always loaded
	FCollisionQueryParams Q(SCENE_QUERY_STAT(JinnistanPlace), true, P);
	if (OnFoot) Q.AddIgnoredActor(OnFoot);
	FHitResult Hit;
	const FVector Start(Where.X, Where.Y, Where.Z + 50000.f);
	const FVector End(Where.X, Where.Y, Where.Z - 50000.f);
	FVector Dest = Where;
	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Q)) Dest = Hit.ImpactPoint;
	else if (PendingWait < 0.f)
	{
		// nothing below yet: the area (e.g. the valley, which streams in only when you are there) is still loading.
		// Hold the pawn in the air and try again every tick (Tick) instead of dropping it through the ground.
		PendingWhere = Where;
		PendingWait = 0.f;
		Say(TEXT("Loading the area..."), FColor::Cyan);
	}
	if (PendingWait >= 0.f && PendingWait < 20.f && Dest == Where)
	{
		const FVector Hold(Where.X, Where.Y, Where.Z + 3000.f);
		P->SetActorLocation(Hold, false, nullptr, ETeleportType::ResetPhysics);
		if (ACharacter* C = Cast<ACharacter>(P))
		{
			C->GetCharacterMovement()->StopMovementImmediately();
			C->GetCharacterMovement()->SetMovementMode(MOVE_Flying);
		}
		else if (UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(P->GetRootComponent()))
		{
			Body->SetPhysicsLinearVelocity(FVector::ZeroVector);
			Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
		}
		return;
	}
	PendingWait = -1.f;

	const FRotator Rot(0.f, P->GetActorRotation().Yaw, 0.f); // also turns a flipped car upright
	if (ACharacter* C = Cast<ACharacter>(P))
	{
		Dest.Z += C->GetDefaultHalfHeight() + 20.f;
		C->GetCharacterMovement()->StopMovementImmediately();
		C->SetActorLocationAndRotation(Dest, Rot, false, nullptr, ETeleportType::ResetPhysics);
		C->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
	}
	else
	{
		Dest.Z += 150.f;
		P->SetActorLocationAndRotation(Dest, Rot, false, nullptr, ETeleportType::ResetPhysics);
		if (UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(P->GetRootComponent()))
		{
			Body->SetPhysicsLinearVelocity(FVector::ZeroVector);
			Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
		}
	}
	LastSafe = Dest;
}

void AJinnistanPlayerController::Respawn()
{
	if (bMap) ToggleMap();
	if (!LastSafe.IsNearlyZero())
	{
		PlacePawnAt(LastSafe);
		return;
	}
	if (const AActor* Start = UGameplayStatics::GetActorOfClass(this, APlayerStart::StaticClass()))
		PlacePawnAt(Start->GetActorLocation());
	else
		TravelTo(Places[0].XY);
}

TArray<TPair<FString, FVector2D>> AJinnistanPlayerController::PlaceList() const
{
	TArray<TPair<FString, FVector2D>> Out;
	for (const FPlace& P : Places) Out.Add(TPair<FString, FVector2D>(P.Name, P.XY));
	return Out;
}

void AJinnistanPlayerController::TravelTo(const FVector2D& XY)
{
	PlacePawnAt(FVector(XY.X, XY.Y, 0.f));
}

// ---------------------------------------------------------------- 3D map

void AJinnistanPlayerController::ToggleMap()
{
	if (Menu.IsValid()) CloseMenu();
	APawn* P = GetPawn();
	if (!P) return;
	if (!bMap)
	{
		// camera high above you, looking north and down at 70 degrees
		const float Back = MapHeight / FMath::Tan(FMath::DegreesToRadians(MapPitch));
		const FVector Loc = P->GetActorLocation() + FVector(0.f, Back, MapHeight);
		MapCamera = GetWorld()->SpawnActor<ACameraActor>(Loc, FRotator(-MapPitch, -90.f, 0.f));
		if (!MapCamera) return;
		MapCamera->GetCameraComponent()->SetFieldOfView(60.f);
		MapCamera->GetCameraComponent()->bConstrainAspectRatio = false;
		// colourful, map-like look: punchy saturation + contrast, no vignette/grain/haze-wash, bright and
		// clear so the whole city reads from above instead of a flat beige haze.
		{
			FPostProcessSettings& PP = MapCamera->GetCameraComponent()->PostProcessSettings;
			PP.bOverride_ColorSaturation = true;  PP.ColorSaturation = FVector4(1.12f, 1.12f, 1.12f, 1.0f); // the ground has its real colours now: no boost needed
			PP.bOverride_ColorContrast = true;    PP.ColorContrast = FVector4(1.04f, 1.04f, 1.04f, 1.0f);
			PP.bOverride_ColorGain = true;        PP.ColorGain = FVector4(1.05f, 1.06f, 1.07f, 1.0f);
			PP.bOverride_WhiteTemp = true;        PP.WhiteTemp = 6700.f;                                    // neutral, not sepia/blue
			PP.bOverride_VignetteIntensity = true; PP.VignetteIntensity = 0.f;
			PP.bOverride_FilmGrainIntensity = true; PP.FilmGrainIntensity = 0.f;
			PP.bOverride_SceneFringeIntensity = true; PP.SceneFringeIntensity = 0.f;
			PP.bOverride_BloomIntensity = true;   PP.BloomIntensity = 0.15f;
			PP.bOverride_AmbientOcclusionIntensity = true; PP.AmbientOcclusionIntensity = 0.15f;
			PP.bOverride_AutoExposureBias = true; PP.AutoExposureBias = 0.5f;
		}
		// clear the dusty haze while the map is open so roads/greens read crisply from above
		if (AJinnistanWeather* W = Weather()) W->bSuspendHaze = true;
		bMap = true;
		WalkShapes = StreamingSourceShapes;
		MapClearAir(true);
		MapStreaming();
		BuildMapLayer();
		UseContexts(OnFoot != nullptr);
		SetViewTargetWithBlend(MapCamera, 0.6f, VTBlend_EaseInOut, 2.f);
		bShowMouseCursor = true;
		FInputModeGameAndUI Mode;
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		Mode.SetHideCursorDuringCapture(false);
		SetInputMode(Mode);
		Say(TEXT("MAP: click = go there   wheel or + / - = zoom   right-drag or WASD = move   M = back"), FColor::Cyan);
		return;
	}
	bMap = false;
	MapClearAir(false);
	MapStreaming();
	if (MapLayer.IsValid() && GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(MapLayer.ToSharedRef());
	MapLayer.Reset();
	if (AJinnistanWeather* W = Weather()) W->bSuspendHaze = false;   // restore the haze on the ground
	SetViewTargetWithBlend(P, 0.5f, VTBlend_EaseInOut, 2.f);
	if (MapCamera) { MapCamera->Destroy(); MapCamera = nullptr; }
	bShowMouseCursor = false;
	SetInputMode(FInputModeGameOnly());
	UseContexts(OnFoot != nullptr);
}

void AJinnistanPlayerController::MapZoom(float Dir)
{
	if (!bMap || !MapCamera) return;
	const float Tan = FMath::Tan(FMath::DegreesToRadians(MapPitch));
	const FVector Focus = MapCamera->GetActorLocation() - FVector(0.f, MapHeight / Tan, MapHeight);
	// 40 m .. 38 km of height: zoom right down to a single street, or all the way out to the whole city
	MapHeight = FMath::Clamp(MapHeight * (Dir > 0.f ? 1.3f : 1.f / 1.3f), 4000.f, 2400000.f);
	MapCamera->SetActorLocation(Focus + FVector(0.f, MapHeight / Tan, MapHeight));
	MapStreaming();
}

void AJinnistanPlayerController::MapSetView(const FVector2D& Centre, float Height)
{
	if (!bMap || !MapCamera) return;
	MapHeight = FMath::Clamp(Height, 4000.f, 2400000.f);
	MapCamera->SetActorLocation(FVector(Centre.X, Centre.Y + MapHeight / FMath::Tan(FMath::DegreesToRadians(MapPitch)), MapHeight));
	MapStreaming();
}

void AJinnistanPlayerController::MapDrag(const FVector2D& Delta)
{
	if (!bMap || !MapCamera) return;
	const float K = MapHeight * 0.75f;
	MapCamera->AddActorWorldOffset(FVector(-Delta.X * K, -Delta.Y * K, 0.f));
}

// the further out the map camera is, the more of the city is kept loaded, so the full map shows every district
// from above, clouds, fog and air haze would hide the city: switch them off while the map is open
void AJinnistanPlayerController::MapClearAir(bool bClear)
{
	if (!GEngine || !GEngine->GameViewport) return;
	FEngineShowFlags& F = GEngine->GameViewport->EngineShowFlags;
	F.SetCloud(!bClear);
	F.SetFog(!bClear);
	F.SetVolumetricFog(!bClear);
	F.SetAtmosphere(!bClear);
}

void AJinnistanPlayerController::MapStreaming()
{
	UpdateMapUnderlay();
	if (!bMap) { StreamingSourceShapes = WalkShapes; return; }
	FStreamingSourceShape All;
	All.bUseGridLoadingRange = false;
	// the source sits at the map camera, MapHeight above the ground: a radius below the height never reaches the
	// city (zoomed out only the always-loaded roads showed). Cover the ground the 60-degree view sees: about
	// 1.9 x height across, so height x 2.3 from the camera reaches every visible district.
	All.Radius = FMath::Clamp(MapHeight * 2.3f, 60000.f, 4000000.f);
	StreamingSourceShapes = { All };
}

// The picture covers a square of the world (T_MapUnderlay.json: east0 -6122 m, south0 -9643 m, 19 700 m across). It lies
// 1.2 m above street level so the always-loaded ground does not hide it; buildings that are loaded stand up through it.
// Only from higher than 800 m: closer in, the real streets show.
void AJinnistanPlayerController::UpdateMapUnderlay()
{
	const bool bShow = bMap && MapHeight > 80000.f;
	if (!bShow) { if (MapUnderlay) { MapUnderlay->SetActorHiddenInGame(true); MapUnderlay->SetActorEnableCollision(false); } return; }   // hidden actors still block traces
	if (!MapUnderlay)
	{
		UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Jinnistan/Materials/Map/SM_MapPlane.SM_MapPlane"));
		UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Jinnistan/Materials/Map/M_MapUnderlay.M_MapUnderlay"));
		if (!Plane || !Mat || !GetWorld()) return;
		const float E0 = -612200.f, S0 = -964300.f, Size = 1970000.f;          // cm
		FActorSpawnParameters SP; SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(FVector(E0 + Size / 2.f, S0 + Size / 2.f, 120.f), FRotator::ZeroRotator, SP);
		if (!A) return;
		A->SetMobility(EComponentMobility::Movable);
		UStaticMeshComponent* C = A->GetStaticMeshComponent();
		C->SetStaticMesh(Plane);
		C->SetMaterial(0, Mat);
		C->SetWorldScale3D(FVector(Size / 100.f, Size / 100.f, 1.f));          // the plane is 1 m across
		C->SetCastShadow(false);
		C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);                  // map clicks land on it where nothing is loaded
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		C->bNeverDistanceCull = true;
		C->SetBoundsScale(1.f);
		MapUnderlay = A;
	}
	MapUnderlay->SetActorHiddenInGame(false);
	MapUnderlay->SetActorEnableCollision(true);
}

void AJinnistanPlayerController::BuildMapLayer()
{
	if (MapLayer.IsValid() || !GEngine || !GEngine->GameViewport) return;
	TWeakObjectPtr<AJinnistanPlayerController> W(this);
	const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
	auto Btn = [White](const TCHAR* T, TFunction<void()> F)
	{
		return SNew(SBox).WidthOverride(150.f).HeightOverride(44.f).Padding(FMargin(0.f, 3.f))
		[
			SNew(SButton).HAlign(HAlign_Center).VAlign(VAlign_Center).ButtonColorAndOpacity(FLinearColor(0.02f, 0.07f, 0.05f, 0.92f))
			.OnClicked_Lambda([F]() { F(); return FReply::Handled(); })
			[ SNew(STextBlock).Text(FText::FromString(T)).Font(FCoreStyle::GetDefaultFontStyle("Bold", 13)).ColorAndOpacity(FLinearColor::White) ]
		];
	};
	MapLayer = SNew(SJinnMapLayer, this)
	[
		SNew(SBox).HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(FMargin(0.f, 0.f, 22.f, 0.f))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ Btn(TEXT("Zoom in  +"), [W]() { if (W.IsValid()) W->MapZoom(-1.f); }) ]
			+ SVerticalBox::Slot().AutoHeight()[ Btn(TEXT("Zoom out  -"), [W]() { if (W.IsValid()) W->MapZoom(1.f); }) ]
			+ SVerticalBox::Slot().AutoHeight()[ Btn(TEXT("Full map"), [W]() { if (W.IsValid()) W->MapSetView(FVector2D(90000.f, 60000.f), 1650000.f); }) ]
			+ SVerticalBox::Slot().AutoHeight()[ Btn(TEXT("My position"), [W]() { if (W.IsValid() && W->GetPawn()) W->MapSetView(FVector2D(W->GetPawn()->GetActorLocation()), 60000.f); }) ]
			+ SVerticalBox::Slot().AutoHeight()[ Btn(TEXT("Close map"), [W]() { if (W.IsValid()) W->ToggleMap(); }) ]
		]
	];
	GEngine->GameViewport->AddViewportWidgetContent(MapLayer.ToSharedRef(), 20);
}

void AJinnistanPlayerController::MapClick()
{
	if (!bMap) return;
	FHitResult Hit;
	if (!GetHitResultUnderCursor(ECC_Visibility, true, Hit) || !Hit.bBlockingHit) return;
	ToggleMap();
	PlacePawnAt(Hit.ImpactPoint);
}

// ---------------------------------------------------------------- minimap

void AJinnistanPlayerController::BuildMiniMap()
{
	if (MiniRig || !GetWorld()) return;
	MiniRT = NewObject<UTextureRenderTarget2D>(this);
	MiniRT->RenderTargetFormat = RTF_RGBA8;
	MiniRT->ClearColor = FLinearColor(0.02f, 0.03f, 0.04f, 1.f);
	MiniRT->bAutoGenerateMips = false;
	MiniRT->InitAutoFormat(320, 320);
	MiniRT->UpdateResourceImmediate(true);

	MiniRig = GetWorld()->SpawnActor<AActor>();
	MiniCap = NewObject<USceneCaptureComponent2D>(MiniRig);
	MiniRig->SetRootComponent(MiniCap);
	MiniCap->RegisterComponent();
	MiniCap->TextureTarget = MiniRT;
	MiniCap->ProjectionType = ECameraProjectionMode::Orthographic;
	MiniCap->OrthoWidth = 26000.f * MiniOverscan;     // 260 m across the minimap (plus corners for rotation)
	// Capture the final lit image (roads, buildings, ground in colour). The earlier white box was NOT an
	// exposure problem -- it was the missing bAlwaysPersistRenderingState (set above) that made on-demand
	// captures render a blank frame. Base colour rendered empty on this config, so use final colour, which
	// matches what the 3D-map camera shows.
	MiniCap->CaptureSource = SCS_FinalColorLDR;
	MiniCap->bCaptureEveryFrame = false;              // we drive it on a timer, cheaper on the Air
	MiniCap->bCaptureOnMovement = false;
	// REQUIRED for on-demand CaptureScene(): without a persisted rendering state the manual capture renders
	// a blank/white frame (this was the real cause of the white minimap, not the exposure).
	MiniCap->bAlwaysPersistRenderingState = true;
	MiniCap->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_RenderScenePrimitives;
	// keep the map flat and cheap: no fog / shadows / heavy post, just colours and roads from above
	MiniCap->ShowFlags.SetFog(false);
	MiniCap->ShowFlags.SetVolumetricFog(false);
	MiniCap->ShowFlags.SetDynamicShadows(false);
	MiniCap->ShowFlags.SetMotionBlur(false);
	MiniCap->ShowFlags.SetBloom(false);
	MiniCap->ShowFlags.SetLumenGlobalIllumination(false);
	MiniCap->ShowFlags.SetLumenReflections(false);
	MiniCap->ShowFlags.SetCloud(false);
	MiniCap->ShowFlags.SetAntiAliasing(false);
	MiniCap->ShowFlags.SetTemporalAA(false);
	MiniCap->ShowFlags.SetAmbientOcclusion(false);
	MiniCap->ShowFlags.SetDistanceFieldAO(false);
	MiniCap->ShowFlags.SetScreenSpaceReflections(false);
	MiniCap->ShowFlags.SetLensFlares(false);
	MiniCap->MaxViewDistanceOverride = 30000.f;
	// Base-colour capture needs no exposure/tonemap settings at all (that whole path is bypassed).

	MiniBrush.SetResourceObject(MiniRT);
	MiniBrush.DrawAs = ESlateBrushDrawType::Image;
	MiniBrush.TintColor = FSlateColor(FLinearColor::White);
	MiniBrush.ImageSize = FVector2D(170.f, 170.f);

	const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
	FSlateFontInfo PointerFont = FCoreStyle::GetDefaultFontStyle("Bold", 22);   // owner: was 46, too big for the 170 px map
	PointerFont.OutlineSettings = FFontOutlineSettings(2, FLinearColor(0.f, 0.06f, 0.01f, 0.95f));   // dark edge: readable on any map colour
	MiniMap = SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(FMargin(16.f, 16.f))
	[
		SNew(SBox).WidthOverride(182.f).HeightOverride(182.f)
		[
			SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.02f, 0.02f, 0.03f, 0.9f)).Padding(FMargin(6.f))
			[
				// clip: the map image rotates under the player and must never leave its frame
				SNew(SOverlay).Clipping(EWidgetClipping::ClipToBounds)
				+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
				[
					SAssignNew(MiniImage, SImage).Image(&MiniBrush).RenderTransformPivot(FVector2D(0.5f, 0.5f))
				]
				// a bright triangle at the centre = you, always pointing up (map rotates under it)
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SNew(STextBlock).Text(FText::FromString(TEXT("▲")))
						.Font(PointerFont)
						.ColorAndOpacity(FLinearColor(0.28f, 1.f, 0.36f))   // light green
				]
				// N travels round the edge so it always marks real north
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SAssignNew(MiniNorth, STextBlock).Text(FText::FromString(TEXT("N"))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
						.ColorAndOpacity(FLinearColor::White).ShadowOffset(FVector2D(1.f, 1.f))
				]
			]
		]
	];
	if (GEngine && GEngine->GameViewport)
		GEngine->GameViewport->AddViewportWidgetContent(MiniMap.ToSharedRef(), 5);
}

void AJinnistanPlayerController::UpdateMiniMap(float Dt)
{
	if (!MiniMap.IsValid() || !MiniCap) return;
	const bool bHide = bMap || Menu.IsValid() || !bMiniMapOn;
	MiniMap->SetVisibility(bHide ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
	if (bHide) return;

	const APawn* P = GetPawn();
	if (!P) return;
	// follow the player from straight above, always north-up so streets keep their real bearings
	MiniRig->SetActorLocation(P->GetActorLocation() + FVector(0.f, 0.f, 12000.f));
	MiniRig->SetActorRotation(FRotator(-90.f, 0.f, 0.f));
	MiniTimer += Dt;
	if (MiniTimer >= 0.6f) { MiniCap->CaptureScene(); MiniTimer = 0.f; }
	// rotate the map image so the way you face is up; the centre triangle stays put
	if (MiniImage.IsValid())
	{
		const float Yaw = OnFoot ? P->GetActorRotation().Yaw : GetControlRotation().Yaw;
		// the capture (pitch -90, yaw 0) has +X (east) up and +Y (south) right, so turning the image by -Yaw puts the heading up
		const float Angle = FMath::DegreesToRadians(-Yaw);
		MiniImage->SetRenderTransform(FSlateRenderTransform(Concatenate(FScale2D(MiniOverscan), FQuat2D(Angle))));
		if (MiniNorth.IsValid()) // north (-Y) is image-left before turning
			MiniNorth->SetRenderTransform(FSlateRenderTransform(FVector2D(-FMath::Cos(Angle), -FMath::Sin(Angle)) * 74.f));
	}
}

void AJinnistanPlayerController::ToggleMiniMap()
{
	bMiniMapOn = !bMiniMapOn;
	Say(bMiniMapOn ? TEXT("Minimap: on") : TEXT("Minimap: off"));
}

// ---------------------------------------------------------------- pause menu (Slate, no Blueprint needed)

void AJinnistanPlayerController::ToggleMenu()
{
	if (bMap) { ToggleMap(); return; } // Esc on the map just closes the map
	if (Menu.IsValid()) CloseMenu(); else OpenMenu();
}

void AJinnistanPlayerController::OpenMenu()
{
	if (!GEngine || !GEngine->GameViewport || Menu.IsValid()) return;
	TWeakObjectPtr<AJinnistanPlayerController> Self(this);
	const FSlateFontInfo Title = FCoreStyle::GetDefaultFontStyle("Bold", 30);
	const FSlateFontInfo Head = FCoreStyle::GetDefaultFontStyle("Bold", 13);
	const FSlateFontInfo Body = FCoreStyle::GetDefaultFontStyle("Regular", 15);
	const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

	auto Button = [Self, Body](const FString& Label, TFunction<void(AJinnistanPlayerController*)> Do) -> TSharedRef<SWidget>
	{
		return SNew(SBox).Padding(FMargin(3.f))
		[
			SNew(SButton).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(10.f, 7.f))
			.OnClicked_Lambda([Self, Do]() { if (AJinnistanPlayerController* PC = Self.Get()) Do(PC); return FReply::Handled(); })
			[ SNew(STextBlock).Text(FText::FromString(Label)).Font(Body) ]
		];
	};
	auto Heading = [Head](const FString& Label) -> TSharedRef<SWidget>
	{
		return SNew(SBox).Padding(FMargin(4.f, 12.f, 4.f, 2.f))
		[ SNew(STextBlock).Text(FText::FromString(Label)).Font(Head).ColorAndOpacity(FLinearColor(0.95f, 0.75f, 0.35f)) ];
	};
	auto Row = [](std::initializer_list<TSharedRef<SWidget>> Items) -> TSharedRef<SWidget>
	{
		TSharedRef<SUniformGridPanel> G = SNew(SUniformGridPanel);
		int32 Col = 0;
		for (const TSharedRef<SWidget>& W : Items) G->AddSlot(Col++, 0)[W];
		return G;
	};

	TSharedRef<SUniformGridPanel> Travel = SNew(SUniformGridPanel);
	for (int32 i = 0; i < UE_ARRAY_COUNT(Places); ++i)
	{
		const FVector2D XY = Places[i].XY;
		Travel->AddSlot(i % 2, i / 2)[Button(Places[i].Name, [XY](AJinnistanPlayerController* PC) { PC->CloseMenu(); PC->TravelTo(XY); })];
	}

	Menu = SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.55f))
		.HAlign(HAlign_Center).VAlign(VAlign_Center)
	[
		SNew(SBox).WidthOverride(560.f)
		[
			SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.04f, 0.05f, 0.06f, 0.92f)).Padding(FMargin(24.f, 18.f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[ SNew(STextBlock).Text(FText::FromString(TEXT("JINNISTAN"))).Font(Title).ColorAndOpacity(FLinearColor(0.98f, 0.82f, 0.4f)) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 8.f)
				[ SNew(STextBlock).Text(FText::FromString(TEXT("Karachi  -  paused"))).Font(Body).ColorAndOpacity(FLinearColor(0.7f, 0.7f, 0.7f)) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ Row({ Button(TEXT("Resume"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); }),
				        Button(TEXT("Respawn"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); PC->Respawn(); }),
				        Button(TEXT("3D Map"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); PC->ToggleMap(); }) }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Heading(TEXT("VEHICLE")) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ Row({ Button(TEXT("Car"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); PC->SpawnCar(); }),
				        Button(TEXT("Bike"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); PC->SpawnBike(); }),
				        Button(TEXT("Helicopter"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); if (!Cast<AJinnistanHeli>(PC->GetPawn())) PC->ToggleHeli(); }),
				        Button(TEXT("On foot"), [](AJinnistanPlayerController* PC) { PC->CloseMenu(); if (Cast<AJinnistanHeli>(PC->GetPawn())) PC->ToggleHeli(); else if (Cast<AJinnistanBike>(PC->GetPawn())) PC->ExitBike(); else if (PC->OnFoot) PC->ToggleVehicle(); }) }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Heading(TEXT("FAST TRAVEL")) ]
				+ SVerticalBox::Slot().AutoHeight()[ Travel ]
				+ SVerticalBox::Slot().AutoHeight()[ Heading(TEXT("TIME OF DAY")) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ Row({ Button(TEXT("Morning"), [](AJinnistanPlayerController* PC) { PC->SetHour(8.f); }),
				        Button(TEXT("Noon"), [](AJinnistanPlayerController* PC) { PC->SetHour(12.5f); }),
				        Button(TEXT("Sunset"), [](AJinnistanPlayerController* PC) { PC->SetHour(18.2f); }),
				        Button(TEXT("Night"), [](AJinnistanPlayerController* PC) { PC->SetHour(22.f); }) }) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ Row({ Button(TEXT("Weather (G)"), [](AJinnistanPlayerController* PC) { PC->CycleWeather(); }),
				        Button(TEXT("Rain on / off"), [](AJinnistanPlayerController* PC) { PC->ToggleRain(); }),
				        Button(TEXT("Clock speed"), [](AJinnistanPlayerController* PC) { PC->CycleTime(); }) }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Heading(TEXT("GRAPHICS")) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ Row({ Button(TEXT("Low"), [](AJinnistanPlayerController* PC) { PC->Quality = 0; PC->ApplyQuality(0); }),
				        Button(TEXT("Medium"), [](AJinnistanPlayerController* PC) { PC->Quality = 1; PC->ApplyQuality(1); }),
				        Button(TEXT("High"), [](AJinnistanPlayerController* PC) { PC->Quality = 2; PC->ApplyQuality(2); }),
				        Button(TEXT("Ultra"), [](AJinnistanPlayerController* PC) { PC->Quality = 3; PC->ApplyQuality(3); }) }) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ Row({ Button(TEXT("Ray Tracing  on / off"), [](AJinnistanPlayerController* PC) { PC->ToggleRayTracing(); }) }) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 14.f, 0.f, 0.f)
				[ Button(TEXT("Quit game"), [](AJinnistanPlayerController* PC) { UKismetSystemLibrary::QuitGame(PC, PC, EQuitPreference::Quit, false); }) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 10.f, 0.f, 0.f)
				[ SNew(STextBlock).Font(FCoreStyle::GetDefaultFontStyle("Regular", 11)).ColorAndOpacity(FLinearColor(0.6f, 0.6f, 0.6f))
				  .Text(FText::FromString(TEXT("WASD move  -  mouse look  -  E car  -  H helicopter  -  M map  -  Backspace respawn  -  T clock  -  Y rain  -  P quality"))) ]
			]
		]
	];
	GEngine->GameViewport->AddViewportWidgetContent(Menu.ToSharedRef(), 100);
	UseContexts(OnFoot != nullptr);
	bShowMouseCursor = true;
	FInputModeGameAndUI Mode;
	Mode.SetWidgetToFocus(Menu);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	Mode.SetHideCursorDuringCapture(false);
	SetInputMode(Mode);
	SetPause(true);
}

void AJinnistanPlayerController::CloseMenu()
{
	if (!Menu.IsValid()) return;
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(Menu.ToSharedRef());
	Menu.Reset();
	SetPause(false);
	if (!bMap)
	{
		bShowMouseCursor = false;
		SetInputMode(FInputModeGameOnly());
	}
	UseContexts(OnFoot != nullptr);
}
