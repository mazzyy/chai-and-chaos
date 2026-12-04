#include "JinnistanBike.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"

// W throttle, S brake / reverse, A/D steer, Left Shift = boost. Meshes: tools/hero/bike.py (x forward, ground at 0).
static constexpr float HalfH = 90.f;          // capsule half height: the capsule centre rides 90 cm above the road
static constexpr float WheelR = 30.f;

AJinnistanBike::AJinnistanBike()
{
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessAI = EAutoPossessAI::Disabled;
	Hull = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Hull"));
	Hull->InitCapsuleSize(40.f, HalfH);
	Hull->SetCollisionProfileName(TEXT("Pawn"));
	RootComponent = Hull;
	Lean = CreateDefaultSubobject<USceneComponent>(TEXT("Lean"));
	Lean->SetupAttachment(Hull);
	Lean->SetRelativeLocation(FVector(0.f, 0.f, -HalfH));   // lean about the tyre contact line

	auto MakeMesh = [this](const TCHAR* Name, const TCHAR* Path) {
		// the mesh is loaded in BeginPlay (a constructor reference would root it and its materials in the editor);
		// the folder is in DirectoriesToAlwaysCook so it ships
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Lean);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->ComponentTags.Add(FName(Path));
		return C;
	};
	Body = MakeMesh(TEXT("Body"), TEXT("/Game/Jinnistan/Hero/bike/SM_Bike_Body/StaticMeshes/SM_Bike_Body.SM_Bike_Body"));
	FrontWheel = MakeMesh(TEXT("FrontWheel"), TEXT("/Game/Jinnistan/Hero/bike/SM_Bike_Wheel/StaticMeshes/SM_Bike_Wheel.SM_Bike_Wheel"));
	FrontWheel->SetRelativeLocation(FVector(62.f, 0.f, WheelR));
	RearWheel = MakeMesh(TEXT("RearWheel"), TEXT("/Game/Jinnistan/Hero/bike/SM_Bike_Wheel/StaticMeshes/SM_Bike_Wheel.SM_Bike_Wheel"));
	RearWheel->SetRelativeLocation(FVector(-62.f, 0.f, WheelR));

	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(Hull);
	Arm->TargetArmLength = 480.f;
	Arm->SocketOffset = FVector(0.f, 0.f, 140.f);
	Arm->SetRelativeRotation(FRotator(-12.f, 0.f, 0.f));
	Arm->bUsePawnControlRotation = false;
	Arm->bInheritPitch = false;
	Arm->bInheritRoll = false;
	Arm->bEnableCameraRotationLag = true;
	Arm->CameraRotationLagSpeed = 5.f;
	Arm->bEnableCameraLag = true;
	Arm->CameraLagSpeed = 12.f;
	Cam = CreateDefaultSubobject<UCameraComponent>(TEXT("Cam"));
	Cam->SetupAttachment(Arm);
	Cam->SetFieldOfView(85.f);
}

void AJinnistanBike::Tick(float Dt)
{
	Super::Tick(Dt);
	APlayerController* PC = Cast<APlayerController>(GetController());
	float Throttle = 0.f, Steer = 0.f, Boost = 1.f;
	if (PC)
	{
		if (PC->IsInputKeyDown(EKeys::W) || PC->IsInputKeyDown(EKeys::Up)) Throttle += 1.f;
		if (PC->IsInputKeyDown(EKeys::S) || PC->IsInputKeyDown(EKeys::Down)) Throttle -= 1.f;
		if (PC->IsInputKeyDown(EKeys::D) || PC->IsInputKeyDown(EKeys::Right)) Steer += 1.f;
		if (PC->IsInputKeyDown(EKeys::A) || PC->IsInputKeyDown(EKeys::Left)) Steer -= 1.f;
		if (PC->IsInputKeyDown(EKeys::LeftShift)) Boost = 1.35f;
	}
	const float Max = 2200.f * Boost;                          // ~80 km/h, ~105 with boost
	if (Throttle > 0.f) Speed = FMath::Min(Speed + 650.f * Dt, Max);
	else if (Throttle < 0.f) Speed = Speed > 0.f ? FMath::Max(Speed - 1800.f * Dt, 0.f) : FMath::Max(Speed - 300.f * Dt, -350.f);
	else Speed = FMath::FInterpTo(Speed, 0.f, Dt, 0.6f);      // engine braking / rolling

	// steer: tight at walking pace, gentle at speed
	const float A = FMath::Abs(Speed);
	const float YawRate = Steer * FMath::Clamp(A / 300.f, 0.f, 1.f) * FMath::Lerp(85.f, 32.f, FMath::Clamp(A / 2200.f, 0.f, 1.f)) * FMath::Sign(Speed + 1.f);
	FRotator R = GetActorRotation();
	R.Yaw += YawRate * Dt;

	// move, sliding off walls
	const FVector Fw = FRotator(0.f, R.Yaw, 0.f).Vector();
	FHitResult Hit;
	SetActorRotation(FRotator(R.Pitch, R.Yaw, 0.f));
	AddActorWorldOffset(Fw * Speed * Dt, true, &Hit);
	if (Hit.bBlockingHit)
	{
		Speed *= -0.15f;
		AddActorWorldOffset(FVector::VectorPlaneProject(Fw * 30.f, Hit.Normal), true);
	}

	// stick to the road: front and rear traces set the height and the pitch
	FCollisionQueryParams Q(SCENE_QUERY_STAT(Bike), false, this);
	const FVector C = GetActorLocation();
	auto Ground = [&](const FVector& P, FVector& Out) {
		FHitResult G;
		if (GetWorld()->LineTraceSingleByChannel(G, P + FVector(0.f, 0.f, 120.f), P - FVector(0.f, 0.f, 260.f), ECC_Visibility, Q)) { Out = G.ImpactPoint; return true; }
		return false;
	};
	FVector GF, GR;
	const bool bF = Ground(C + Fw * 62.f, GF), bR = Ground(C - Fw * 62.f, GR);
	if (bF && bR)
	{
		Fall = 0.f;
		const float Z = (GF.Z + GR.Z) * 0.5f + HalfH;
		const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(GF.Z - GR.Z, 124.f));
		SetActorLocation(FVector(C.X, C.Y, FMath::FInterpTo(C.Z, Z, Dt, 18.f)));
		SetActorRotation(FRotator(FMath::FInterpTo(R.Pitch, Pitch, Dt, 10.f), R.Yaw, 0.f));
	}
	else
	{
		Fall += 980.f * Dt;
		AddActorWorldOffset(FVector(0.f, 0.f, -Fall * Dt), true);
	}

	// lean into the turn (looks only) and roll the wheels
	Roll = FMath::FInterpTo(Roll, Steer * FMath::Clamp(A / 1500.f, 0.f, 1.f) * 28.f, Dt, 4.f);
	if (Lean) Lean->SetRelativeRotation(FRotator(0.f, 0.f, Roll));
	WheelAngle = FMath::Fmod(WheelAngle - Speed * Dt / WheelR * 57.2958f, 360.f);
	if (FrontWheel) FrontWheel->SetRelativeRotation(FRotator(WheelAngle, Steer * 12.f, 0.f));
	if (RearWheel) RearWheel->SetRelativeRotation(FRotator(WheelAngle, 0.f, 0.f));
}

void AJinnistanBike::BeginPlay()
{
	Super::BeginPlay();
	TArray<UStaticMeshComponent*> Comps;
	GetComponents<UStaticMeshComponent>(Comps);
	for (UStaticMeshComponent* C : Comps)
		if (C && !C->GetStaticMesh() && C->ComponentTags.Num() > 0)
			C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *C->ComponentTags[0].ToString()));
}
