#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "JinnistanGameMode.generated.h"

/** Walk as the template's third-person character; the player controller handles getting into cars. */
UCLASS()
class JINNISTAN_API AJinnistanGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AJinnistanGameMode();
	/** Spawns the player as usual, then dresses the walker as the hero (UJinnHeroLook). */
	virtual void RestartPlayer(AController* NewPlayer) override;
};
