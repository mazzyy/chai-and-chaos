#include "JinnistanHeli.h"
#include "Camera/CameraComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"

// Arcade flight: W/S forward/back, A/D turn, Space up, Left Ctrl down, Left Shift faster; the mouse orbits the camera.
// The meshes (tools/hero/heli.py) face +X; rotor and tail rotor are separate so they can spin.
AJinnistanHeli::AJinnistanHeli()
{
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessAI = EAutoPossessAI::Disabled;

	Hull = CreateDefaultSubobject<USphereComponent>(TEXT("Hull"));
	Hull->InitSphereRadius(320.f);
	Hull->SetCollisionProfileName(TEXT("Pawn"));
	RootComponent = Hull;

	Tilt = CreateDefaultSubobject<USceneComponent>(TEXT("Tilt"));
	Tilt->SetupAttachment(Hull);

	auto MakeMesh = [this](const TCHAR* Name, const TCHAR* Path) {
		// the mesh is loaded in BeginPlay (a constructor reference would root it and its materials in the editor);
		// the folder is in DirectoriesToAlwaysCook so it ships
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Tilt);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->ComponentTags.Add(FName(Path));
		return C;
	};
	Body = MakeMesh(TEXT("Body"), TEXT("/Game/Jinnistan/Hero/heli/SM_Heli_Body/StaticMeshes/SM_Heli_Body.SM_Heli_Body"));
	Body->SetRelativeLocation(FVector(0.f, 0.f, -170.f));        // skids (1.5 m below the cabin centre) touch when the hull does
	Rotor = MakeMesh(TEXT("Rotor"), TEXT("/Game/Jinnistan/Hero/heli/SM_Heli_Rotor/StaticMeshes/SM_Heli_Rotor.SM_Heli_Rotor"));
	Rotor->SetRelativeLocation(FVector(20.f, 0.f, -15.f));       // hub: tools/hero/heli.py HUB, minus the body drop
	TailRotor = MakeMesh(TEXT("TailRotor"), TEXT("/Game/Jinnistan/Hero/heli/SM_Heli_TailRotor/StaticMeshes/SM_Heli_TailRotor.SM_Heli_TailRotor"));
	TailRotor->SetRelativeLocation(FVector(-805.f, 36.f, -92.f)); // TAIL

	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(Hull);
	Arm->TargetArmLength = 2200.f;
	Arm->SocketOffset = FVector(0.f, 0.f, 350.f);
	Arm->bUsePawnControlRotation = true;
	Arm->bEnableCameraLag = true;
	Arm->CameraLagSpeed = 6.f;
	Arm->bDoCollisionTest = false;
	Cam = CreateDefaultSubobject<UCameraComponent>(TEXT("Cam"));
	Cam->SetupAttachment(Arm);
	Cam->SetFieldOfView(80.f);
}

void AJinnistanHeli::Tick(float Dt)
{
	Super::Tick(Dt);
	Spin += Dt * 1500.f;
	if (Rotor) Rotor->SetRelativeRotation(FRotator(0.f, FMath::Fmod(Spin, 360.f), 0.f));
	if (TailRotor) TailRotor->SetRelativeRotation(FRotator(FMath::Fmod(Spin * 1.6f, 360.f), 0.f, 0.f));

	APlayerController* PC = Cast<APlayerController>(GetController());
	float Fwd = 0.f, Turn = 0.f, Up = 0.f, Boost = 1.f;
	if (PC)
	{
		if (PC->IsInputKeyDown(EKeys::W) || PC->IsInputKeyDown(EKeys::Up)) Fwd += 1.f;
		if (PC->IsInputKeyDown(EKeys::S) || PC->IsInputKeyDown(EKeys::Down)) Fwd -= 1.f;
		if (PC->IsInputKeyDown(EKeys::D) || PC->IsInputKeyDown(EKeys::Right)) Turn += 1.f;
		if (PC->IsInputKeyDown(EKeys::A) || PC->IsInputKeyDown(EKeys::Left)) Turn -= 1.f;
		if (PC->IsInputKeyDown(EKeys::SpaceBar)) Up += 1.f;
		if (PC->IsInputKeyDown(EKeys::LeftControl) || PC->IsInputKeyDown(EKeys::C)) Up -= 1.f;
		if (PC->IsInputKeyDown(EKeys::LeftShift)) Boost = 2.5f;
		float MX = 0.f, MY = 0.f;
		PC->GetInputMouseDelta(MX, MY);
		FRotator R = PC->GetControlRotation();
		R.Yaw += MX * 2.f;
		R.Pitch = FMath::ClampAngle(R.Pitch + MY * 2.f, -80.f, 20.f);
		PC->SetControlRotation(R);
	}
	// turn the airframe, and let the camera swing round with it
	const float YawRate = 70.f * Turn;
	AddActorWorldRotation(FRotator(0.f, YawRate * Dt, 0.f));
	if (PC) PC->SetControlRotation(PC->GetControlRotation() + FRotator(0.f, YawRate * Dt, 0.f));

	const FVector Fw = GetActorForwardVector().GetSafeNormal2D();
	const FVector Want = Fw * Fwd * 4200.f * Boost + FVector(0.f, 0.f, Up * 1500.f * (Boost > 1.f ? 1.6f : 1.f));
	Vel = FMath::VInterpTo(Vel, Want, Dt, 1.6f);
	FHitResult Hit;
	AddActorWorldOffset(Vel * Dt, true, &Hit);
	if (Hit.bBlockingHit)                                    // slide along walls / settle on roofs and ground
	{
		Vel = FVector::VectorPlaneProject(Vel, Hit.Normal) * 0.5f;
		AddActorWorldOffset(FVector::VectorPlaneProject(Vel * Dt, Hit.Normal), true);
	}
	// lean into the motion (looks only)
	Nose = FMath::FInterpTo(Nose, -Fwd * 12.f * (Boost > 1.f ? 1.4f : 1.f), Dt, 2.5f);
	Bank = FMath::FInterpTo(Bank, Turn * 14.f, Dt, 2.5f);
	if (Tilt) Tilt->SetRelativeRotation(FRotator(Nose, 0.f, Bank));
}

void AJinnistanHeli::BeginPlay()
{
	Super::BeginPlay();
	TArray<UStaticMeshComponent*> Comps;
	GetComponents<UStaticMeshComponent>(Comps);
	for (UStaticMeshComponent* C : Comps)
		if (C && !C->GetStaticMesh() && C->ComponentTags.Num() > 0)
			C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *C->ComponentTags[0].ToString()));
}
