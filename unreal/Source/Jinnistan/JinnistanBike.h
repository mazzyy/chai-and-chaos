// Arcade 70cc commuter motorbike: follows the ground with traces, leans into turns (no physics sim).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "JinnistanBike.generated.h"

class UCapsuleComponent;
class UStaticMeshComponent;
class USpringArmComponent;
class UCameraComponent;

UCLASS()
class JINNISTAN_API AJinnistanBike : public APawn
{
	GENERATED_BODY()

public:
	AJinnistanBike();
	virtual void Tick(float DeltaSeconds) override;
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Hull;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Lean;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrontWheel;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RearWheel;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Cam;

private:
	float Speed = 0.f;      // cm/s along the heading
	float Fall = 0.f;       // cm/s downwards when airborne
	float Roll = 0.f;
	float WheelAngle = 0.f;
};
