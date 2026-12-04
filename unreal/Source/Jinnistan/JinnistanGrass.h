#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "JinnistanGrass.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

/** Real-blade grass on every lawn near the player: traces the ground in 5 m cells and plants clumps where the surface is grass.
 *  No collision, nothing stored in the level. */
UCLASS()
class JINNISTAN_API AJinnistanGrass : public AActor
{
	GENERATED_BODY()
public:
	AJinnistanGrass();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	float Radius = 3400.f;      // cm
	float Density = 2.6f;       // clumps per square metre
private:
	void Plant(const FIntPoint& Cell, const FVector& Eye);
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Pool;
	TMap<FIntPoint, TArray<UInstancedStaticMeshComponent*>> Cells;
	float Clock = 0.f;
};
