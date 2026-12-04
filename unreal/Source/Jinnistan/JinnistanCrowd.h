#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "JinnistanCrowd.generated.h"

class UAnimSequence;
class USkeletalMesh;
class USkeletalMeshComponent;
class UCapsuleComponent;
class UAudioComponent;
class USoundBase;
class USoundAttenuation;

/** What a person is doing right now; the animation reads it every frame. */
UENUM()
enum class EJinnAct : uint8 { Stand, Walk, Talk, Work };

/** Animation for street people without an Animation Blueprint: plays the retargeted idle or walk, cross-fades
 *  between them (0.3 s), and adds hand-made motion on top: head turns to whoever is speaking, nods, hand gestures
 *  while speaking, a stirring arm for tea makers. Bones are found by name for every skeleton family we use
 *  (Avaturn, Character Creator, Mixamo). */
USTRUCT()
struct FJinnNPCAnimProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()
	FJinnNPCAnimProxy() {}
	FJinnNPCAnimProxy(UAnimInstance* In) : FAnimInstanceProxy(In) {}
	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	UAnimSequence* Cur = nullptr;
	UAnimSequence* Prev = nullptr;
	float CurTime = 0.f, PrevTime = 0.f, Fade = 1.f, Clock = 0.f, Seed = 0.f;
	EJinnAct Act = EJinnAct::Stand;
	bool bSpeaking = false;
	FVector LookCS = FVector::ZeroVector;    // where to look, in component space
	FVector FwdCS = FVector(0, 1, 0);        // the mesh's forward in component space
	int32 Head = INDEX_NONE, Neck = INDEX_NONE, Spine = INDEX_NONE;
	int32 UpperArm[2] = { INDEX_NONE, INDEX_NONE }, ForeArm[2] = { INDEX_NONE, INDEX_NONE };
};

UCLASS(Transient)
class JINNISTAN_API UJinnNPCAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
	void Play(UAnimSequence* Seq, float Rate = 1.f);
	void FindBones();
	UPROPERTY() TObjectPtr<UAnimSequence> Cur;
	UPROPERTY() TObjectPtr<UAnimSequence> Prev;
	float CurTime = 0.f, PrevTime = 0.f, Fade = 1.f, Rate = 1.f, Clock = 0.f, Seed = 0.f;
	EJinnAct Act = EJinnAct::Stand;
	bool bSpeaking = false;
	FVector LookWorld = FVector::ZeroVector;
	FVector FwdCS = FVector(0, 1, 0);
	int32 Head = INDEX_NONE, Neck = INDEX_NONE, Spine = INDEX_NONE;
	int32 UpperArm[2] = { INDEX_NONE, INDEX_NONE }, ForeArm[2] = { INDEX_NONE, INDEX_NONE };
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FJinnNPCAnimProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override { delete InProxy; }
	friend struct FJinnNPCAnimProxy;
};

/** One street person: capsule (the player bumps into them), skinned mesh, simple brain set by AJinnistanCrowd. */
UCLASS()
class JINNISTAN_API AJinnistanNPC : public AActor
{
	GENERATED_BODY()
public:
	AJinnistanNPC();
	virtual void Tick(float DeltaSeconds) override;
	void Setup(USkeletalMesh* Mesh, UAnimSequence* Idle, UAnimSequence* Walk, float InSeed);
	void SetAct(EJinnAct NewAct);
	void SnapToGround();
	// walking along a lane (AJinnistanCrowd's table), or standing at a spot
	int32 Lane = -1;
	float LaneT = 0.f;       // position along the lane in points
	int32 Dir = 1;
	float Speed = 135.f;     // cm/s
	float Wait = 0.f;
	float MinZ = -1.e9f;     // cm: ground height from the crowd table (valley); the ground under it may load first
	UPROPERTY() TObjectPtr<UCapsuleComponent> Capsule;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Body;
	UPROPERTY() TObjectPtr<UAnimSequence> IdleAnim;
	UPROPERTY() TObjectPtr<UAnimSequence> WalkAnim;
	EJinnAct Act = EJinnAct::Stand;
private:
	float GroundClock = 0.f;
};

/** Spawns and runs the crowd of the area the player is in (JinnistanCrowdData.inc: Burns Road, Saddar, Empress Market,
 *  Mazar-e-Quaid, Clifton, Sea View, Green Valley), within 350 m of its centre; clears it when the player leaves. */
UCLASS()
class JINNISTAN_API AJinnistanCrowd : public AActor
{
	GENERATED_BODY()
public:
	AJinnistanCrowd();
	virtual void Tick(float DeltaSeconds) override;
	float ShowRadius = 35000.f;   // cm: people appear within 350 m of the street centre
private:
	void SpawnAll(int32 Area);
	void Clear();
	void UpdateGroups(float Dt);
	bool LoadTypes();
	struct FType { USkeletalMesh* Mesh; UAnimSequence* Idle; UAnimSequence* Walk; bool bWoman; };
	TArray<FType> Types;
	FType Police{};                                       // Sindh police (Kind 3 spots), not in the random mix
	UPROPERTY() TArray<TObjectPtr<AActor>> Parked;       // parked vehicles of the active area
	UPROPERTY() TArray<TObjectPtr<USoundBase>> Barks;    // street voice calls (Content/Jinnistan/Sound/S_Bark*)
	UPROPERTY() TObjectPtr<USoundBase> AmbCity;
	UPROPERTY() TObjectPtr<USoundBase> AmbBirds;
	UPROPERTY() TObjectPtr<USoundBase> AmbSea;
	UPROPERTY() TObjectPtr<USoundAttenuation> VoiceFalloff;
	UPROPERTY() TObjectPtr<UAudioComponent> Ambience;
	UPROPERTY() TObjectPtr<UAudioComponent> Ambience2;
	float BarkClock = 3.f;
	void Sounds(int32 Area);
	void Bark();
	UPROPERTY() TArray<TObjectPtr<UObject>> KeepLoaded;   // Types holds raw pointers: without this the garbage collector
	                                                      // freed the characters after the first area was cleared (crash)
	UPROPERTY() TArray<TObjectPtr<AJinnistanNPC>> People;
	TArray<int32> PeopleGroup;
	TMap<int32, TArray<int32>> Groups;
	TMap<int32, float> GroupClock;
	TMap<int32, int32> GroupSpeaker;
	float Clock = 0.f;
	bool bTypesTried = false;
	int32 ActiveArea = -1;      // GCrowdAreas index whose people are out, -1 none
float DebugAt = 0.f;
};
