#include "JinnistanGrass.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"

namespace { constexpr float CellCm = 500.f; }

AJinnistanGrass::AJinnistanGrass()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

void AJinnistanGrass::BeginPlay()
{
	Super::BeginPlay();
	for (const TCHAR* N : { TEXT("NT_GrassLawn"), TEXT("NT_GrassMix"), TEXT("NT_GrassTall") })
		if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Jinnistan/Hero/nature/Grass/%s/StaticMeshes/%s.%s"), N, N, N))) Meshes.Add(M);
	UE_LOG(LogTemp, Display, TEXT("[jinn-grass] %d meshes"), Meshes.Num());
}

void AJinnistanGrass::Plant(const FIntPoint& Cell, const FVector& Eye)
{
	TArray<UInstancedStaticMeshComponent*>& Out = Cells.Add(Cell);
	FRandomStream R(Cell.X * 73856093 ^ Cell.Y * 19349663);
	TArray<TArray<FTransform>> T; T.SetNum(Meshes.Num());
	FCollisionQueryParams Q(SCENE_QUERY_STAT(JinnGrass), true, this);
	Q.bReturnFaceIndex = true;
	if (const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0)) Q.AddIgnoredActor(P);
	const int32 N = FMath::RoundToInt(Density * CellCm * CellCm / 10000.f);
	for (int32 i = 0; i < N; ++i)
	{
		const float X = (Cell.X + R.FRand()) * CellCm, Y = (Cell.Y + R.FRand()) * CellCm;
		const float Pick = R.FRand(), Yaw = R.FRand() * 360.f, Sc = R.FRandRange(0.75f, 1.35f);
		// wild and dry in patches, short lawn in others
		const float Patch = 0.5f + 0.5f * FMath::PerlinNoise2D(FVector2D(X, Y) / 1700.f);
		FHitResult H;
		if (!GetWorld()->LineTraceSingleByChannel(H, FVector(X, Y, Eye.Z + 600.f), FVector(X, Y, Eye.Z - 1500.f), ECC_Visibility, Q)) continue;
		if (H.ImpactNormal.Z < 0.8f || !H.Component.IsValid()) continue;
		int32 Section = 0;
		const UMaterialInterface* M = H.Component->GetMaterialFromCollisionFaceIndex(H.FaceIndex, Section);
		if (!M || !M->GetName().Contains(TEXT("Grass"))) continue;
		if (Patch < 0.34f && Pick < 0.45f) continue;              // thin, worn places
		const int32 K = FMath::Min(Meshes.Num() - 1, Patch > 0.62f ? (Pick < 0.55f ? 2 : 1) : (Pick < 0.12f ? 1 : 0));
		T[K].Add(FTransform(FRotator(0.f, Yaw, 0.f), H.ImpactPoint, FVector(Sc, Sc, Sc * R.FRandRange(0.85f, 1.25f))));
	}
	for (int32 K = 0; K < T.Num(); ++K)
	{
		if (!T[K].Num()) continue;
		UInstancedStaticMeshComponent* C = nullptr;
		if (Pool.Num()) C = Pool.Pop();
		else
		{
			C = NewObject<UInstancedStaticMeshComponent>(this);
			C->SetupAttachment(GetRootComponent());
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->CastShadow = false;
			C->bAffectDistanceFieldLighting = false;
			C->bAffectDynamicIndirectLighting = false;
			C->RegisterComponent();
		}
		C->SetStaticMesh(Meshes[K]);
		C->SetCullDistances(int32(Radius * 0.75f), int32(Radius));
		C->SetVisibility(true);
		C->AddInstances(T[K], false, true);
		Out.Add(C);
	}
}

void AJinnistanGrass::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!P || !Meshes.Num()) return;
	const FVector Eye = P->GetActorLocation();
	Clock += DeltaSeconds;
	if (Clock < 2.f) return;                                       // let the first cells stream in
	const FIntPoint Mid(FMath::FloorToInt(Eye.X / CellCm), FMath::FloorToInt(Eye.Y / CellCm));
	const int32 Rc = FMath::CeilToInt(Radius / CellCm);
	for (auto It = Cells.CreateIterator(); It; ++It)
		if (FMath::Max(FMath::Abs(It.Key().X - Mid.X), FMath::Abs(It.Key().Y - Mid.Y)) > Rc + 1)
		{
			for (UInstancedStaticMeshComponent* C : It.Value()) { C->ClearInstances(); C->SetVisibility(false); Pool.Add(C); }
			It.RemoveCurrent();
		}
	int32 Budget = 2;                                              // two cells a frame, nearest first
	for (int32 Ring = 0; Ring <= Rc && Budget > 0; ++Ring)
		for (int32 X = -Ring; X <= Ring && Budget > 0; ++X)
			for (int32 Y = -Ring; Y <= Ring && Budget > 0; ++Y)
			{
				if (FMath::Max(FMath::Abs(X), FMath::Abs(Y)) != Ring || X * X + Y * Y > Rc * Rc) continue;
				const FIntPoint C(Mid.X + X, Mid.Y + Y);
				if (!Cells.Contains(C)) { Plant(C, Eye); --Budget; }
			}
}
