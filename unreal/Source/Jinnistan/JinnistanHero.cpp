#include "JinnistanHero.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Misc/CommandLine.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogJinnHero, Log, All);

// ---------------------------------------------------------------------------------------------------------------
// pose copy

void FJinnHeroAnimProxy::BuildMap(const USkeletalMesh* Target, const USkeletalMesh* Source)
{
	MappedTarget = Target;
	MappedSource = Source;
	const FReferenceSkeleton& T = Target->GetRefSkeleton();
	const FReferenceSkeleton& S = Source->GetRefSkeleton();
	TargetToSource.Init(INDEX_NONE, T.GetNum());
	int32 Shared = 0;
	float MaxAngle = 0.f;
	FName Worst;
	for (int32 i = 0; i < T.GetNum(); ++i)
	{
		const int32 s = S.FindBoneIndex(T.GetBoneName(i));
		TargetToSource[i] = s;
		if (s != INDEX_NONE)
		{
			++Shared;
			const float A = FMath::RadiansToDegrees(T.GetRefBonePose()[i].GetRotation().AngularDistance(S.GetRefBonePose()[s].GetRotation()));
			if (A > MaxAngle) { MaxAngle = A; Worst = T.GetBoneName(i); }
		}
	}
	SourceRef = S.GetRefBonePose();
	TargetPelvis = T.FindBoneIndex(TEXT("pelvis"));
	const int32 SourcePelvis = S.FindBoneIndex(TEXT("pelvis"));
	PelvisScale = 1.f;
	if (TargetPelvis != INDEX_NONE && SourcePelvis != INDEX_NONE)
	{
		const float Ht = T.GetRefBonePose()[TargetPelvis].GetTranslation().Size();
		const float Hs = S.GetRefBonePose()[SourcePelvis].GetTranslation().Size();
		PelvisScale = Hs > 1.f ? Ht / Hs : 1.f;
	}
	UE_LOG(LogJinnHero, Log, TEXT("pose map %s <- %s: %d of %d bones shared, pelvis scale %.3f, largest bind-pose rotation difference %.1f deg (%s)"),
		*Target->GetName(), *Source->GetName(), Shared, T.GetNum(), PelvisScale, MaxAngle, *Worst.ToString());
}

void FJinnHeroAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
	SourceLocal.Reset();
	const UJinnHeroAnimInstance* Inst = Cast<UJinnHeroAnimInstance>(InAnimInstance);
	USkeletalMeshComponent* Src = Inst ? Inst->Source.Get() : nullptr;
	const USkeletalMeshComponent* Me = InAnimInstance->GetSkelMeshComponent();
	const USkeletalMesh* Target = Me ? Me->GetSkeletalMeshAsset() : nullptr;
	const USkeletalMesh* Source = Src ? Src->GetSkeletalMeshAsset() : nullptr;
	if (!Target || !Source)
	{
		return;
	}
	if (MappedTarget.Get() != Target || MappedSource.Get() != Source)
	{
		BuildMap(Target, Source);
	}
	const TArrayView<const FTransform> Local = Src->GetBoneSpaceTransformsView();
	if (Local.Num() == SourceRef.Num())
	{
		SourceLocal.Append(Local.GetData(), Local.Num());
	}
}

bool FJinnHeroAnimProxy::Evaluate(FPoseContext& Output)
{
	FCompactPose& Pose = Output.Pose;
	Pose.ResetToRefPose();
	if (SourceLocal.Num() == 0)
	{
		return true;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (const FCompactPoseBoneIndex I : Pose.ForEachBoneIndex())
	{
		const int32 M = Bones.MakeMeshPoseIndex(I).GetInt();
		const int32 S = TargetToSource.IsValidIndex(M) ? TargetToSource[M] : INDEX_NONE;
		if (S == INDEX_NONE || !SourceLocal.IsValidIndex(S))
		{
			continue;
		}
		FTransform& T = Pose[I];
		T.SetRotation(SourceLocal[S].GetRotation());
		if (M == 0)
		{
			T.SetTranslation(SourceLocal[S].GetTranslation());
		}
		else if (M == TargetPelvis)
		{
			T.SetTranslation(T.GetTranslation() + (SourceLocal[S].GetTranslation() - SourceRef[S].GetTranslation()) * PelvisScale);
		}
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------------
// hero look

UJinnHeroLook::UJinnHeroLook()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;
}

void UJinnHeroLook::BeginPlay()
{
	Super::BeginPlay();
	ACharacter* Owner = Cast<ACharacter>(GetOwner());
	USkeletalMeshComponent* Manny = Owner ? Owner->GetMesh() : nullptr;
	UClass* Cls = HeroClass.TryLoadClass<AActor>();
	if (!Manny || !Cls)
	{
		UE_LOG(LogJinnHero, Warning, TEXT("hero not loaded (mesh %d, class %s): keeping Manny"), Manny != nullptr, *HeroClass.ToString());
		return;
	}
	FActorSpawnParameters P;
	P.Owner = Owner;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Hero = GetWorld()->SpawnActor<AActor>(Cls, Manny->GetComponentTransform(), P);
	if (!Hero)
	{
		UE_LOG(LogJinnHero, Warning, TEXT("could not spawn %s: keeping Manny"), *Cls->GetName());
		return;
	}
	Hero->SetActorEnableCollision(false);
	Hero->AttachToComponent(Manny, FAttachmentTransformRules::SnapToTargetNotIncludingScale);

	USkeletalMeshComponent* Body = nullptr;
	TArray<USkeletalMeshComponent*> Meshes;
	Hero->GetComponents(Meshes);
	for (USkeletalMeshComponent* C : Meshes)
	{
		UE_LOG(LogJinnHero, Log, TEXT("hero part %s: %s, anim %s, leader %s"), *C->GetName(),
			C->GetSkeletalMeshAsset() ? *C->GetSkeletalMeshAsset()->GetName() : TEXT("-"),
			C->GetAnimInstance() ? *C->GetAnimInstance()->GetClass()->GetName() : TEXT("-"),
			C->LeaderPoseComponent.IsValid() ? *C->LeaderPoseComponent->GetName() : TEXT("-"));
		if (!Body && C->GetName().Contains(TEXT("Body")) && C->GetSkeletalMeshAsset())
		{
			Body = C;
		}
	}
	if (!Body)
	{
		UE_LOG(LogJinnHero, Warning, TEXT("no Body mesh on %s: keeping Manny"), *Cls->GetName());
		Hero->Destroy();
		Hero = nullptr;
		return;
	}

	// Manny keeps animating (movement, jumps, the anim blueprint's state machine) but is not drawn
	Manny->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Manny->SetVisibility(false);
	Manny->SetCastShadow(false);

	Body->AddTickPrerequisiteComponent(Manny);
	Body->SetAnimInstanceClass(UJinnHeroAnimInstance::StaticClass());
	if (UJinnHeroAnimInstance* A = Cast<UJinnHeroAnimInstance>(Body->GetAnimInstance()))
	{
		A->Source = Manny;
	}

	if (USkeletalMesh* Cloth = Cast<USkeletalMesh>(Outfit.TryLoad()))
	{
		USkeletalMeshComponent* O = NewObject<USkeletalMeshComponent>(Hero, TEXT("Outfit"));
		O->SetSkeletalMeshAsset(Cloth);
		O->SetupAttachment(Body);
		O->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		O->RegisterComponent();
		Hero->AddInstanceComponent(O);
		O->SetLeaderPoseComponent(Body);
	}
	else
	{
		UE_LOG(LogJinnHero, Warning, TEXT("outfit %s not found: hero has no clothes"), *Outfit.ToString());
	}
	UE_LOG(LogJinnHero, Log, TEXT("player dressed as %s"), *Cls->GetName());
	bShots = FParse::Param(FCommandLine::Get(), TEXT("HeroShots"));
}

void UJinnHeroLook::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	// the player controller hides the walker while he drives; the hero is a separate actor, so follow it
	const bool bHidden = GetOwner()->IsHidden();
	if (Hero && bHidden != bWasHidden)
	{
		Hero->SetActorHiddenInGame(bHidden);
		bWasHidden = bHidden;
	}
	if (bShots && Hero)
	{
		TickShots(DeltaTime);
	}
}

void UJinnHeroLook::TickShots(float DeltaTime)
{
	struct FShot { const TCHAR* Name; float Yaw; float Dist; float Height; float LookZ; bool bWalk; };
	static const FShot Shots[] = {
		{TEXT("front"), 0.f, 260.f, 120.f, 100.f, false},
		{TEXT("face"), 10.f, 85.f, 165.f, 160.f, false},
		{TEXT("side"), 90.f, 260.f, 120.f, 100.f, false},
		{TEXT("back"), 180.f, 260.f, 120.f, 100.f, false},
		{TEXT("walk_front"), 20.f, 300.f, 130.f, 100.f, true},
		{TEXT("walk_side"), 80.f, 300.f, 130.f, 100.f, true},
	};
	const float Settle = ShotIndex == 0 ? 12.f : 2.5f;     // streaming and shaders first
	ShotClock += DeltaTime;
	ACharacter* Owner = Cast<ACharacter>(GetOwner());
	APlayerController* PC = Owner ? Cast<APlayerController>(Owner->GetController()) : nullptr;
	if (!PC)
	{
		return;
	}
	if (ShotIndex >= UE_ARRAY_COUNT(Shots))
	{
		if (ShotClock > 2.f)
		{
			UE_LOG(LogJinnHero, Log, TEXT("hero shots done"));
			FGenericPlatformMisc::RequestExit(false);
			bShots = false;
		}
		return;
	}
	const FShot& S = Shots[ShotIndex];
	if (S.bWalk)
	{
		Owner->AddMovementInput(Owner->GetActorForwardVector(), 0.5f);
	}
	if (!ShotCam)
	{
		ShotCam = GetWorld()->SpawnActor<ACameraActor>();
		ShotCam->GetCameraComponent()->SetFieldOfView(40.f);
		ShotCam->GetCameraComponent()->bConstrainAspectRatio = false;
		PC->SetViewTarget(ShotCam);
	}
	const FVector Feet = Owner->GetMesh()->GetComponentLocation();
	const FRotator Facing(0.f, Owner->GetActorRotation().Yaw + S.Yaw, 0.f);
	const FVector Eye = Feet + Facing.Vector() * S.Dist + FVector(0, 0, S.Height);
	const FVector Look = Feet + FVector(0, 0, S.LookZ);
	ShotCam->SetActorLocationAndRotation(Eye, (Look - Eye).Rotation());
	if (ShotClock > Settle)
	{
		const FString File = FString::Printf(TEXT("/Volumes/CrucialSSD/ue_scratch/jc/out/hero_game_%d_%s.png"), ShotIndex, S.Name);
		FScreenshotRequest::RequestScreenshot(File, false, false);
		UE_LOG(LogJinnHero, Log, TEXT("shot %s"), *File);
		++ShotIndex;
		ShotClock = 0.f;
	}
}

void UJinnHeroLook::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Hero)
	{
		Hero->Destroy();
		Hero = nullptr;
	}
	Super::EndPlay(Reason);
}
