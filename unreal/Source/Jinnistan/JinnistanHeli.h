// A simple flyable city helicopter for looking at Karachi from above (arcade controls, no physics sim).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "JinnistanHeli.generated.h"

class USphereComponent;
class UStaticMeshComponent;
class USpringArmComponent;
class UCameraComponent;

UCLASS()
class JINNISTAN_API AJinnistanHeli : public APawn
{
	GENERATED_BODY()

public:
	AJinnistanHeli();
	virtual void Tick(float DeltaSeconds) override;
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere) TObjectPtr<USphereComponent> Hull;          // collision with buildings / ground
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Tilt;           // visual bank / pitch
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Rotor;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> TailRotor;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Cam;

private:
	FVector Vel = FVector::ZeroVector;
	float Spin = 0.f;
	float Bank = 0.f;
	float Nose = 0.f;
};
