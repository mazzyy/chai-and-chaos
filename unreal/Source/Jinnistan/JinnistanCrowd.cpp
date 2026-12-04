#include "JinnistanCrowd.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimNodeBase.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"

namespace
{
#include "JinnistanCrowdData.inc"
	struct FTypeDef { const TCHAR* Id; bool bWoman; };
	const FTypeDef GTypes[] = {
		// ImranA, ImranB and Maryam (Character Creator skeletons) are left out until their retarget moves: it stays in the A pose
		{ TEXT("Carry"), false }, { TEXT("Hoodie"), false },
		{ TEXT("KurtaBrown"), false }, { TEXT("KurtaOrange"), false }, { TEXT("Pattern"), false }, { TEXT("Suit"), false },
		{ TEXT("Polo"), false }, { TEXT("OfficeWoman"), true }, { TEXT("Girl"), true }, { TEXT("Saree"), true },
		{ TEXT("Amir"), false },
	};
	constexpr float HalfHeight = 90.f;
	FString Short(const FName& N)
	{
		FString S = N.ToString().ToLower();
		int32 C;
		if (S.FindLastChar(TEXT(':'), C)) S = S.Mid(C + 1);
		return S;
	}
}

// ---------------------------------------------------------------- animation

void UJinnNPCAnim::FindBones()
{
	const USkeletalMeshComponent* C = GetSkelMeshComponent();
	const USkeletalMesh* M = C ? C->GetSkeletalMeshAsset() : nullptr;
	if (!M) return;
	const FReferenceSkeleton& RS = M->GetRefSkeleton();
	FVector Toe = FVector::ZeroVector, Foot = FVector::ZeroVector;
	int32 NT = 0, NF = 0;
	for (int32 i = 0; i < RS.GetNum(); ++i)
	{
		const FString S = Short(RS.GetBoneName(i));
		if (S == TEXT("head") || S == TEXT("cc_base_head")) Head = i;
		else if (S == TEXT("neck") || S == TEXT("cc_base_necktwist01")) Neck = i;
		else if (S == TEXT("spine1") || S == TEXT("cc_base_spine01")) Spine = i;
		else if (S == TEXT("rightarm") || S == TEXT("cc_base_r_upperarm")) UpperArm[0] = i;
		else if (S == TEXT("leftarm") || S == TEXT("cc_base_l_upperarm")) UpperArm[1] = i;
		else if (S == TEXT("rightforearm") || S == TEXT("cc_base_r_forearm")) ForeArm[0] = i;
		else if (S == TEXT("leftforearm") || S == TEXT("cc_base_l_forearm")) ForeArm[1] = i;
		const bool bToe = S.Contains(TEXT("toebase")) || S == TEXT("cc_base_l_toebase") || S == TEXT("cc_base_r_toebase");
		const bool bFoot = S.EndsWith(TEXT("foot"));
		if (bToe || bFoot)
		{
			const FVector P = FAnimationRuntime::GetComponentSpaceTransformRefPose(RS, i).GetLocation();
			if (bToe) { Toe += P; ++NT; } else { Foot += P; ++NF; }
		}
	}
	if (NT && NF)
	{
		FVector F = Toe / NT - Foot / NF;
		F.Z = 0.f;
		if (F.Normalize()) FwdCS = F;
	}
}

void UJinnNPCAnim::Play(UAnimSequence* Seq, float InRate)
{
	Rate = InRate;
	if (!Seq || Seq == Cur) return;
	Prev = Cur;
	PrevTime = CurTime;
	Cur = Seq;
	CurTime = Seed * Seq->GetPlayLength();
	Fade = Prev ? 0.f : 1.f;
}

void UJinnNPCAnim::NativeUpdateAnimation(float Dt)
{
	Super::NativeUpdateAnimation(Dt);
	Clock += Dt;
	if (Cur)
	{
		const float L = FMath::Max(Cur->GetPlayLength(), 0.01f);
		CurTime = FMath::Fmod(CurTime + Dt * Rate, L);
	}
	if (Prev)
	{
		const float L = FMath::Max(Prev->GetPlayLength(), 0.01f);
		PrevTime = FMath::Fmod(PrevTime + Dt, L);
	}
	Fade = FMath::Min(1.f, Fade + Dt / 0.3f);
	if (Fade >= 1.f) Prev = nullptr;
}

void FJinnNPCAnimProxy::PreUpdate(UAnimInstance* In, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(In, DeltaSeconds);
	const UJinnNPCAnim* A = CastChecked<UJinnNPCAnim>(In);
	Cur = A->Cur; Prev = A->Prev; CurTime = A->CurTime; PrevTime = A->PrevTime; Fade = A->Fade; Clock = A->Clock; Seed = A->Seed;
	Act = A->Act; bSpeaking = A->bSpeaking; FwdCS = A->FwdCS;
	Head = A->Head; Neck = A->Neck; Spine = A->Spine;
	for (int32 s = 0; s < 2; ++s) { UpperArm[s] = A->UpperArm[s]; ForeArm[s] = A->ForeArm[s]; }
	if (const USkeletalMeshComponent* C = A->GetSkelMeshComponent())
		LookCS = C->GetComponentTransform().InverseTransformPosition(A->LookWorld);
}

bool FJinnNPCAnimProxy::Evaluate(FPoseContext& Output)
{
	if (!Cur)
	{
		Output.ResetToRefPose();
		return true;
	}
	{
		FAnimationPoseData Data(Output);
		Cur->GetAnimationPose(Data, FAnimExtractContext(double(CurTime), false, FDeltaTimeRecord(), true));
	}
	if (Prev && Fade < 1.f)
	{
		FPoseContext P(Output), Mix(Output);
		FAnimationPoseData PD(P), OD(Output), MD(Mix);
		Prev->GetAnimationPose(PD, FAnimExtractContext(double(PrevTime), false, FDeltaTimeRecord(), true));
		FAnimationRuntime::BlendTwoPosesTogether(PD, OD, 1.f - Fade, MD);
		Output.Pose = Mix.Pose;
		Output.Curve = Mix.Curve;
	}
	// rotations only: every bone keeps the character's own bone lengths (the retargeted clips carry broken
	// translations for these skeletons) and the root stays put, so the walk plays in place and the actor moves
	for (int32 BI = 0; BI < Output.Pose.GetNumBones(); ++BI)
	{
		const FCompactPoseBoneIndex B(BI);
		const FTransform& Ref = Output.Pose.GetRefPose(B);       // the root carries the skeleton's x100 unit scale
		Output.Pose[B].SetTranslation(Ref.GetTranslation());
		Output.Pose[B].SetScale3D(Ref.GetScale3D());
	}
	if (Act != EJinnAct::Talk && Act != EJinnAct::Work) return true;

	// ---- hand-made layer: rotations given in component space, turned into each bone's local rotation
	const FBoneContainer& BC = Output.Pose.GetBoneContainer();
	auto CI = [&BC](int32 MeshIdx) { return MeshIdx == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIdx)); };
	FCSPose<FCompactPose> CS;
	CS.InitPose(Output.Pose);
	auto Rotate = [&](const FCompactPoseBoneIndex B, const FQuat& Q)
	{
		if (!B.IsValid()) return;
		const FCompactPoseBoneIndex P = BC.GetParentBoneIndex(B);
		const FQuat Qp = P.IsValid() ? CS.GetComponentSpaceTransform(P).GetRotation() : FQuat::Identity;
		FTransform& L = Output.Pose[B];
		L.SetRotation((Qp.Inverse() * Q * Qp * L.GetRotation()).GetNormalized());
	};
	const FVector Up = FVector::UpVector, Fwd = FwdCS, Right = FVector::CrossProduct(Up, Fwd);
	const float T = Clock + Seed * 10.f;
	const FCompactPoseBoneIndex H = CI(Head);
	if (Act == EJinnAct::Talk && H.IsValid())
	{
		// look at whoever matters, then a nod (listening) or livelier head motion (speaking)
		FVector D = LookCS - CS.GetComponentSpaceTransform(H).GetLocation();
		D.Z = 0.f;
		float Yaw = 0.f;
		if (D.Normalize())
			Yaw = FMath::Clamp(FMath::Atan2(FVector::DotProduct(D, Right), FVector::DotProduct(D, Fwd)), -1.f, 1.f);
		const FQuat QY(Up, Yaw * 0.75f);
		const float Nod = bSpeaking ? FMath::Sin(T * 3.1f) * 0.07f + FMath::Sin(T * 1.3f) * 0.04f : FMath::Max(0.f, FMath::Sin(T * 1.9f)) * 0.09f;
		const FQuat QP(QY.RotateVector(Right), Nod);
		Rotate(CI(Neck), FQuat(Up, Yaw * 0.25f));
		Rotate(H, QP * QY);
	}
	const bool bTea = Act == EJinnAct::Work;
	for (int32 s = 0; s < 2; ++s)
	{
		const FVector Out = s == 0 ? Right : -Right;
		float Lift = 0.f;
		if (bTea && s == 0) Lift = 1.2f;                                   // stirring arm held over the pot
		else if (bSpeaking)
			Lift = FMath::Max(0.f, 0.45f + 0.55f * FMath::Sin(T * (1.6f + 0.3f * s) + s * 2.1f)) * (s == 0 ? 0.9f : 0.55f);
		if (Lift <= 0.01f) continue;
		const FVector Down = -Up;
		Rotate(CI(UpperArm[s]), FQuat::FindBetweenNormals(Down, (Down + Fwd * 0.22f * Lift + Out * 0.12f * Lift).GetSafeNormal()));
		FVector To = (Down * FMath::Cos(Lift) + Fwd * FMath::Sin(Lift)).GetSafeNormal();
		if (bTea && s == 0) To = FQuat(Up, FMath::Sin(T * 4.f) * 0.35f).RotateVector(To);
		else To = (To + Out * 0.15f * FMath::Sin(T * 2.3f + s)).GetSafeNormal();
		Rotate(CI(ForeArm[s]), FQuat::FindBetweenNormals(Down, To));
	}
	if (bTea && H.IsValid())
		Rotate(H, FQuat(Right, 0.25f));                                     // looking down at the pot
	return true;
}

// ---------------------------------------------------------------- one person

AJinnistanNPC::AJinnistanNPC()
{
	PrimaryActorTick.bCanEverTick = true;
	Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Capsule"));
	Capsule->InitCapsuleSize(32.f, HalfHeight);
	Capsule->SetCollisionProfileName(TEXT("Pawn"));
	Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Capsule->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	// people never shove the player: moved capsules that block pawns pushed (and once threw) the player around
	Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	RootComponent = Capsule;
	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Capsule);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetRelativeLocation(FVector(0.f, 0.f, -HalfHeight));
	Body->bEnableUpdateRateOptimizations = true;
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
}

void AJinnistanNPC::Setup(USkeletalMesh* Mesh, UAnimSequence* Idle, UAnimSequence* Walk, float InSeed)
{
	IdleAnim = Idle; WalkAnim = Walk;
	Body->SetAnimInstanceClass(UJinnNPCAnim::StaticClass());
	Body->SetSkeletalMeshAsset(Mesh);
	if (UJinnNPCAnim* A = Cast<UJinnNPCAnim>(Body->GetAnimInstance()))
	{
		A->Seed = InSeed;
		A->FindBones();
		const FVector F = A->FwdCS;
		Body->SetRelativeRotation(FRotator(0.f, -FMath::RadiansToDegrees(FMath::Atan2(F.Y, F.X)), 0.f));
		A->LookWorld = GetActorLocation() + GetActorForwardVector() * 300.f;
	}
	SetAct(Act);
}

void AJinnistanNPC::SetAct(EJinnAct NewAct)
{
	Act = NewAct;
	if (UJinnNPCAnim* A = Cast<UJinnNPCAnim>(Body->GetAnimInstance()))
	{
		A->Act = NewAct;
		A->Play(NewAct == EJinnAct::Walk ? WalkAnim.Get() : IdleAnim.Get(), NewAct == EJinnAct::Walk ? Speed / 140.f : 0.85f + 0.3f * A->Seed);
	}
}

void AJinnistanNPC::SnapToGround()
{
	const FVector P = GetActorLocation();
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(JinnNPCGround), false, this);
	// start just above the feet (not above the head), or balconies and awnings count as ground
	const float FeetZ = FMath::Max(P.Z - HalfHeight, MinZ);
	float Z = MinZ > -1.e8f ? MinZ : P.Z - HalfHeight;
	if (GetWorld()->LineTraceSingleByChannel(Hit, FVector(P.X, P.Y, FeetZ + 70.f), FVector(P.X, P.Y, FeetZ - 3000.f), ECC_Visibility, Q))
		Z = MinZ > -1.e8f && Hit.ImpactPoint.Z < MinZ - 150.f ? MinZ : Hit.ImpactPoint.Z;   // far below = valley not loaded yet
	SetActorLocation(FVector(P.X, P.Y, Z + HalfHeight));
}

void AJinnistanNPC::Tick(float Dt)
{
	Super::Tick(Dt);
	GroundClock += Dt;
	if (GroundClock > (Act == EJinnAct::Walk ? 0.2f : 1.5f))
	{
		GroundClock = 0.f;
		SnapToGround();
	}
	if (Lane < 0) return;
	const FCrowdLane& L = GCrowdLanes[Lane];
	if (Wait > 0.f)
	{
		Wait -= Dt;
		if (Wait <= 0.f) SetAct(EJinnAct::Walk);
		return;
	}
	// stop for the player in front, carry on when the way is clear
	if (const APawn* Me = UGameplayStatics::GetPlayerPawn(this, 0))
	{
		const FVector D = Me->GetActorLocation() - GetActorLocation();
		// never step into the player (a teleported capsule shoves the player along): stop when close in front or beside
		const float Dot = FVector::DotProduct(D.GetSafeNormal2D(), GetActorForwardVector());
		if ((D.SizeSquared2D() < 150.f * 150.f && Dot > 0.4f) || (D.SizeSquared2D() < 115.f * 115.f && Dot > -0.3f))
		{
			if (Act == EJinnAct::Walk) SetAct(EJinnAct::Stand);
			return;
		}
	}
	if (Act != EJinnAct::Walk) SetAct(EJinnAct::Walk);
	LaneT += Dir * Speed * Dt / 200.f;                                       // lane points are 2 m apart
	if (LaneT <= 0.f || LaneT >= L.Num - 1)
	{
		// end of the street: wait a moment, then come back on the other lane of the same pavement
		LaneT = FMath::Clamp(LaneT, 0.f, float(L.Num - 1));
		Lane ^= 1;
		Dir = GCrowdLanes[Lane].Dir;
		Wait = FMath::FRandRange(2.f, 6.f);
		SetAct(EJinnAct::Stand);
		return;
	}
	const int32 i = FMath::Clamp(FMath::FloorToInt(LaneT), 0, L.Num - 2);
	const float f = LaneT - i;
	const FVector3f A = GCrowdLanePts[L.Start + i], B = GCrowdLanePts[L.Start + i + 1];
	const FVector3f P = A + (B - A) * f;
	const FVector2f T = FVector2f(B.X - A.X, B.Y - A.Y).GetSafeNormal() * float(Dir);
	if (P.Z != 0.f) MinZ = P.Z;
	// lanes with heights (the valley path) carry the ground with them; city lanes keep the snapped height
	SetActorLocation(FVector(P.X, P.Y, P.Z != 0.f ? FMath::Max(P.Z + HalfHeight, GetActorLocation().Z - 30.f) : GetActorLocation().Z));
	const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(T.Y, T.X));
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0.f, Yaw, 0.f), Dt, 5.f));
}

// ---------------------------------------------------------------- the crowd

AJinnistanCrowd::AJinnistanCrowd()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

bool AJinnistanCrowd::LoadTypes()
{
	bTypesTried = true;
	for (const FTypeDef& T : GTypes)
	{
		const FString B = FString::Printf(TEXT("/Game/Jinnistan/NPC/%s/"), T.Id);
		FType Ty;
		Ty.Mesh = LoadObject<USkeletalMesh>(nullptr, *(B + FString::Printf(TEXT("SK_%s.SK_%s"), T.Id, T.Id)));
		Ty.Idle = LoadObject<UAnimSequence>(nullptr, *(B + FString::Printf(TEXT("A_%s_Idle.A_%s_Idle"), T.Id, T.Id)));
		Ty.Walk = LoadObject<UAnimSequence>(nullptr, *(B + FString::Printf(TEXT("A_%s_Walk.A_%s_Walk"), T.Id, T.Id)));
		Ty.bWoman = T.bWoman;
		if (Ty.Mesh && Ty.Idle && Ty.Walk)
		{
			Types.Add(Ty);
			KeepLoaded.Append({ Ty.Mesh, Ty.Idle, Ty.Walk });
		}
		else UE_LOG(LogTemp, Warning, TEXT("[jinn-crowd] character %s missing"), T.Id);
	}
	{
		const TCHAR* P = TEXT("/Game/Jinnistan/NPC/Police/");
		Police.Mesh = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%sSK_Police.SK_Police"), P));
		Police.Idle = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%sA_Police_Idle.A_Police_Idle"), P));
		Police.Walk = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%sA_Police_Walk.A_Police_Walk"), P));
		if (Police.Mesh && Police.Idle) KeepLoaded.Append({ Police.Mesh, Police.Idle, Police.Walk });
	}
	for (int32 i = 0; i < 64; ++i)
		if (USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Jinnistan/Sound/S_Bark%d.S_Bark%d"), i, i)))
			Barks.Add(S);
	AmbCity = LoadObject<USoundBase>(nullptr, TEXT("/Game/Jinnistan/Sound/S_Amb_Crowd0.S_Amb_Crowd0"));
	AmbBirds = LoadObject<USoundBase>(nullptr, TEXT("/Game/Jinnistan/Sound/S_Amb_Birds0.S_Amb_Birds0"));
	AmbSea = LoadObject<USoundBase>(nullptr, TEXT("/Game/Jinnistan/Sound/S_Amb_Sea0.S_Amb_Sea0"));
	VoiceFalloff = NewObject<USoundAttenuation>(this);
	VoiceFalloff->Attenuation.bAttenuate = true;
	VoiceFalloff->Attenuation.bSpatialize = true;
	VoiceFalloff->Attenuation.FalloffDistance = 2200.f;
	VoiceFalloff->Attenuation.AttenuationShapeExtents = FVector(250.f);
	UE_LOG(LogTemp, Display, TEXT("[jinn-crowd] %d character types, police %d, %d voice calls, ambience %d"), Types.Num(), Police.Mesh ? 1 : 0, Barks.Num(), AmbCity ? 1 : 0);
	return Types.Num() > 0;
}

void AJinnistanCrowd::SpawnAll(int32 Area)
{
	const FCrowdArea& Ar = GCrowdAreas[Area];
	if (Types.Num() == 0) return;
	FRandomStream R(1234);
	TArray<int32> Men, Women;
	for (int32 i = 0; i < Types.Num(); ++i) (Types[i].bWoman ? Women : Men).Add(i);
	if (Men.Num() == 0) Men = Women;
	if (Women.Num() == 0) Women = Men;
	auto Make = [&](int32 Type, const FVector& At, float Yaw, EJinnAct Act) -> AJinnistanNPC*
	{
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AJinnistanNPC* N = GetWorld()->SpawnActor<AJinnistanNPC>(At, FRotator(0.f, Yaw, 0.f), SP);
		if (!N) return nullptr;
		N->Act = Act;
		if (At.Z > 400.f) N->MinZ = At.Z - 125.f;                         // spot with a real height (valley)
		N->Setup(Types[Type].Mesh, Types[Type].Idle, Types[Type].Walk, R.FRand());
		N->SnapToGround();
		People.Add(N);
		return N;
	};
	TMap<int32, TArray<int32>> UsedInGroup;
	int32 Workers = 0;
	for (int32 si = Ar.SpotStart; si < Ar.SpotStart + Ar.SpotNum; ++si)
	{
		const FCrowdSpot& S = GCrowdSpots[si];
		const FVector At(S.X, S.Y, S.Z + 125.f);
		if (S.Kind == 3)
		{
			if (!Police.Mesh) continue;
			Types.Add(Police);                                       // temporarily, so Make() can use it
			AJinnistanNPC* N = Make(Types.Num() - 1, At, S.Yaw, EJinnAct::Talk);
			Types.Pop();
			if (N) PeopleGroup.Add(-2);
			continue;
		}
		if (S.Group < 0)
		{
			++Workers;
			AJinnistanNPC* N = Make(Men[R.RandRange(0, Men.Num() - 1)], At, S.Yaw, S.Kind == 2 ? EJinnAct::Work : EJinnAct::Talk);
			if (N) PeopleGroup.Add(-2);                                   // shop worker: talks to the street now and then
			continue;
		}
		const bool bWomen = (S.Group % 4) == 3;
		const TArray<int32>& Pool = bWomen ? Women : Men;
		TArray<int32>& Used = UsedInGroup.FindOrAdd(S.Group);
		int32 Ty = Pool[R.RandRange(0, Pool.Num() - 1)];
		for (int32 k = 0; k < 6 && Used.Contains(Ty); ++k) Ty = Pool[R.RandRange(0, Pool.Num() - 1)];
		Used.Add(Ty);
		if (Make(Ty, At, S.Yaw, EJinnAct::Talk))
		{
			PeopleGroup.Add(S.Group);
			Groups.FindOrAdd(S.Group).Add(People.Num() - 1);
		}
	}
	for (int32 w = 0; w < Ar.Walkers && Ar.LaneNum > 0; ++w)
	{
		const int32 Lane = Ar.LaneStart + w % Ar.LaneNum;
		const FCrowdLane& L = GCrowdLanes[Lane];
		const float T = R.FRandRange(1.f, FMath::Max(1.5f, L.Num - 2.f));
		const FVector3f P = GCrowdLanePts[L.Start + FMath::FloorToInt(T)];
		AJinnistanNPC* N = Make(R.RandRange(0, Types.Num() - 1), FVector(P.X, P.Y, P.Z + 125.f), 0.f, EJinnAct::Walk);
		if (!N) continue;
		N->Lane = Lane; N->LaneT = T; N->Dir = L.Dir; N->Speed = R.FRandRange(118.f, 150.f);
		N->SetAct(EJinnAct::Walk);
		PeopleGroup.Add(-1);
	}
	for (const FCrowdProp& Pr : GCrowdProps)
	{
		if (Pr.Area != Area) continue;
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Jinnistan/Vehicles/%s/%s/StaticMeshes/%s.%s"), Pr.Mesh, Pr.Mesh, Pr.Mesh, Pr.Mesh));
		if (!M) continue;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(JinnPark), false, this);
		float Z = 10.f;
		if (GetWorld()->LineTraceSingleByChannel(Hit, FVector(Pr.X, Pr.Y, 600.f), FVector(Pr.X, Pr.Y, -2000.f), ECC_Visibility, Q)) Z = Hit.ImpactPoint.Z;
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* A = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FTransform(FRotator(0.f, Pr.Yaw, 0.f), FVector(Pr.X, Pr.Y, Z)), SP);
		if (!A) continue;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
		C->SetStaticMesh(M);
		C->SetMobility(EComponentMobility::Movable);
		A->SetRootComponent(C);
		C->RegisterComponent();
		A->SetActorLocationAndRotation(FVector(Pr.X, Pr.Y, Z), FRotator(0.f, Pr.Yaw, 0.f));
		C->bAffectDistanceFieldLighting = false;
		Parked.Add(A);
	}
	Sounds(Area);
	UE_LOG(LogTemp, Display, TEXT("[jinn-crowd] %s: %d vehicles parked"), Ar.Name, Parked.Num());
	UE_LOG(LogTemp, Display, TEXT("[jinn-crowd] %s: %d people (%d groups, %d standing)"), Ar.Name, People.Num(), Groups.Num(), Workers);
}

void AJinnistanCrowd::Clear()
{
	for (AJinnistanNPC* N : People) if (IsValid(N)) N->Destroy();
	for (AActor* A : Parked) if (IsValid(A)) A->Destroy();
	Parked.Reset();
	if (Ambience) Ambience->FadeOut(1.5f, 0.f);
	if (Ambience2) Ambience2->FadeOut(1.5f, 0.f);
	People.Reset(); PeopleGroup.Reset(); Groups.Reset(); GroupClock.Reset(); GroupSpeaker.Reset();
}

void AJinnistanCrowd::Sounds(int32 Area)
{
	const FString N = GCrowdAreas[Area].Name;
	USoundBase* A = N == TEXT("Green Valley") ? AmbBirds.Get() : AmbCity.Get();
	USoundBase* B = (N == TEXT("Sea View") || N == TEXT("Clifton") || N == TEXT("Green Valley")) ? AmbSea.Get() : nullptr;
	if (A) { Ambience = UGameplayStatics::CreateSound2D(this, A, N == TEXT("Green Valley") ? 0.5f : 0.45f, 1.f, 0.f, nullptr, true); if (Ambience) Ambience->FadeIn(2.f, 1.f); }
	if (B) { Ambience2 = UGameplayStatics::CreateSound2D(this, B, 0.3f, 1.f, 0.f, nullptr, true); if (Ambience2) Ambience2->FadeIn(2.f, 1.f); }
}

void AJinnistanCrowd::Bark()
{
	// one voice call from someone talking or working near the player (vendors, greetings, chatter)
	const APawn* Me = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Me || Barks.Num() == 0 || People.Num() == 0) return;
	TArray<AJinnistanNPC*> Near;
	for (AJinnistanNPC* N : People)
		if (IsValid(N) && N->Act != EJinnAct::Walk && FVector::DistSquared(N->GetActorLocation(), Me->GetActorLocation()) < 2500.f * 2500.f)
			Near.Add(N);
	if (Near.Num() == 0) return;
	AJinnistanNPC* Who = Near[FMath::RandRange(0, Near.Num() - 1)];
	UGameplayStatics::PlaySoundAtLocation(this, Barks[FMath::RandRange(0, Barks.Num() - 1)], Who->GetActorLocation() + FVector(0, 0, 70.f),
		FMath::FRandRange(0.8f, 1.f), FMath::FRandRange(0.95f, 1.05f), 0.f, VoiceFalloff);
	if (UJinnNPCAnim* A = Cast<UJinnNPCAnim>(Who->Body->GetAnimInstance())) A->bSpeaking = true;
}

void AJinnistanCrowd::UpdateGroups(float Dt)
{
	BarkClock -= Dt;
	if (BarkClock <= 0.f) { BarkClock = FMath::FRandRange(3.5f, 8.f); Bark(); }
	for (auto& G : Groups)
	{
		float& C = GroupClock.FindOrAdd(G.Key);
		int32& Sp = GroupSpeaker.FindOrAdd(G.Key);
		C -= Dt;
		if (C <= 0.f)
		{
			C = FMath::FRandRange(2.5f, 6.5f);
			Sp = FMath::RandRange(0, G.Value.Num() - 1);
		}
		const AJinnistanNPC* Speaker = People.IsValidIndex(G.Value[Sp]) ? People[G.Value[Sp]].Get() : nullptr;
		for (int32 k = 0; k < G.Value.Num(); ++k)
		{
			AJinnistanNPC* N = People.IsValidIndex(G.Value[k]) ? People[G.Value[k]].Get() : nullptr;
			UJinnNPCAnim* A = N ? Cast<UJinnNPCAnim>(N->Body->GetAnimInstance()) : nullptr;
			if (!A || !Speaker) continue;
			A->bSpeaking = k == Sp;
			// the speaker looks at the next person, everyone else at the speaker
			const AJinnistanNPC* Target = k == Sp ? People[G.Value[(k + 1) % G.Value.Num()]].Get() : Speaker;
			const FVector Want = (Target ? Target->GetActorLocation() : N->GetActorLocation() + N->GetActorForwardVector() * 200.f) + FVector(0, 0, 70.f);
			A->LookWorld = FMath::VInterpTo(A->LookWorld, Want, Dt, 4.f);
		}
	}
	// shop workers: now and then call out to the street
	for (int32 i = 0; i < People.Num(); ++i)
	{
		if (PeopleGroup.IsValidIndex(i) && PeopleGroup[i] == -2 && IsValid(People[i]))
			if (UJinnNPCAnim* A = Cast<UJinnNPCAnim>(People[i]->Body->GetAnimInstance()))
			{
				A->bSpeaking = FMath::Sin(A->Clock * 0.45f + A->Seed * 6.f) > 0.55f;
				const FVector Fwd = People[i]->GetActorForwardVector();
				A->LookWorld = People[i]->GetActorLocation() + FVector(0, 0, 70.f) + FQuat(FVector::UpVector, FMath::Sin(A->Clock * 0.3f + A->Seed * 9.f) * 0.8f).RotateVector(Fwd) * 400.f;
			}
	}
}

void AJinnistanCrowd::Tick(float Dt)
{
	Super::Tick(Dt);
	Clock += Dt;
	if (People.Num()) UpdateGroups(Dt);
	if (Clock < 0.5f) return;
	Clock = 0.f;
	const APawn* Me = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Me) return;
	// the nearest area within reach; keep the current one until the player is clearly out of it
	int32 Best = -1;
	float BestD = ShowRadius;
	for (int32 a = 0; a < int32(UE_ARRAY_COUNT(GCrowdAreas)); ++a)
	{
		const float Da = FVector2D::Distance(FVector2D(Me->GetActorLocation()), FVector2D(GCrowdAreas[a].X, GCrowdAreas[a].Y));
		if (Da < (a == ActiveArea ? ShowRadius * 1.2f : BestD)) { Best = a; BestD = Da; if (a == ActiveArea) break; }
	}
	if (Best != ActiveArea)
	{
		Clear();
		ActiveArea = Best;
		if (Best >= 0)
		{
			if (!bTypesTried) LoadTypes();
			SpawnAll(Best);
			DebugAt = 8.f;
		}
	}
	if (DebugAt > 0.f && (DebugAt -= 0.5f) <= 0.f)
	{
		for (int32 i = 0; i < FMath::Min(People.Num(), 6); ++i)
		{
			if (const AJinnistanNPC* N = People[i].Get())
			{
				const USkeletalMeshComponent* B = N->Body;
				const UJinnNPCAnim* A = Cast<UJinnNPCAnim>(B->GetAnimInstance());
				UE_LOG(LogTemp, Display, TEXT("[jinn-crowd] #%d %s at %s act %d mesh %s bounds %s anim %s cur %s head %d fwd %s rendered %d lod %d"), i, *N->GetName(),
					*N->GetActorLocation().ToCompactString(), int32(N->Act), B->GetSkeletalMeshAsset() ? *B->GetSkeletalMeshAsset()->GetName() : TEXT("none"),
					*B->Bounds.BoxExtent.ToCompactString(), A ? TEXT("yes") : TEXT("no"), A && A->Cur ? *A->Cur->GetName() : TEXT("none"), A ? A->Head : -9,
					A ? *A->FwdCS.ToCompactString() : TEXT("-"), B->WasRecentlyRendered(0.5f) ? 1 : 0, B->GetPredictedLODLevel());
			}
		}
	}
	// frame budget: people beyond 90 m are hidden, only the nearest cast shadows, far ones move less often
	for (AJinnistanNPC* N : People)
		if (IsValid(N))
		{
			const float D2 = FVector::DistSquared(N->GetActorLocation(), Me->GetActorLocation());
			N->SetActorTickInterval(D2 > 6000.f * 6000.f ? 0.1f : 0.f);
			N->Body->SetVisibility(D2 < 9000.f * 9000.f);
			N->Body->SetCastShadow(D2 < 2500.f * 2500.f);
		}
}
