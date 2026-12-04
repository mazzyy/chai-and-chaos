#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Components/ActorComponent.h"
#include "JinnistanHero.generated.h"

class USkeletalMeshComponent;

/** Plays another mesh's pose on a MetaHuman body: copies each shared bone's local rotation (Manny and the
 *  MetaHuman skeleton use the same bone names and axes), keeps the MetaHuman's own bone lengths, and moves the
 *  pelvis by the source's motion scaled to the hero's hip height. Bones only the MetaHuman has (twist and
 *  corrective helpers) stay at their bind pose under their parents; the mesh's post-process ABP then drives them. */
struct FJinnHeroAnimProxy : public FAnimInstanceProxy
{
	FJinnHeroAnimProxy() = default;
	explicit FJinnHeroAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

private:
	void BuildMap(const USkeletalMesh* Target, const USkeletalMesh* Source);

	TWeakObjectPtr<const USkeletalMesh> MappedTarget, MappedSource;
	TArray<int32> TargetToSource;         // target mesh bone index -> source mesh bone index (or INDEX_NONE)
	TArray<FTransform> SourceRef;         // source ref local pose, per source bone
	TArray<FTransform> SourceLocal;       // source local pose this frame
	int32 TargetPelvis = INDEX_NONE;
	float PelvisScale = 1.f;
};

UCLASS(Transient, NotBlueprintable)
class JINNISTAN_API UJinnHeroAnimInstance : public UAnimInstance
{
	GENERATED_BODY()
public:
	/** The mesh whose animation the hero plays (the player character's hidden Manny). */
	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> Source;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FJinnHeroAnimProxy(this); }
};

/** Dresses the player character as the hero: spawns the MetaHuman (BP_MH_Hero) on the character's mesh, puts the
 *  shalwar kameez on him and hides Manny, whose animation blueprint keeps running and drives the hero. If the
 *  hero assets are missing, Manny simply stays visible. */
UCLASS(ClassGroup = (Jinnistan), meta = (BlueprintSpawnableComponent))
class JINNISTAN_API UJinnHeroLook : public UActorComponent
{
	GENERATED_BODY()
public:
	UJinnHeroLook();

	UPROPERTY(EditAnywhere, Category = Hero)
	FSoftClassPath HeroClass = FSoftClassPath(TEXT("/Game/Hero/Unpacked/MH_Hero/BP_MH_Hero.BP_MH_Hero_C"));

	UPROPERTY(EditAnywhere, Category = Hero)
	FSoftObjectPath Outfit = FSoftObjectPath(TEXT("/Game/Hero/Outfit/SKM_Hero_ShalwarKameez.SKM_Hero_ShalwarKameez"));

	UPROPERTY(Transient, VisibleInstanceOnly, Category = Hero)
	TObjectPtr<AActor> Hero;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	void TickShots(float DeltaTime);

	bool bWasHidden = false;
	// -HeroShots: frame the hero from a few sides (standing, then walking), save screenshots and quit
	bool bShots = false;
	float ShotClock = 0.f;
	int32 ShotIndex = 0;
	UPROPERTY(Transient)
	TObjectPtr<class ACameraActor> ShotCam;
};
