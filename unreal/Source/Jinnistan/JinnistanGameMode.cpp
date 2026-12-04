#include "JinnistanGameMode.h"
#include "JinnistanPlayerController.h"
#include "JinnistanHero.h"
#include "GameFramework/Character.h"
#include "UObject/ConstructorHelpers.h"

AJinnistanGameMode::AJinnistanGameMode()
{
	static ConstructorHelpers::FClassFinder<APawn> Walker(TEXT("/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter"));
	if (Walker.Succeeded())
	{
		DefaultPawnClass = Walker.Class;
	}
	PlayerControllerClass = AJinnistanPlayerController::StaticClass();
}

void AJinnistanGameMode::RestartPlayer(AController* NewPlayer)
{
	Super::RestartPlayer(NewPlayer);
	ACharacter* C = NewPlayer ? Cast<ACharacter>(NewPlayer->GetPawn()) : nullptr;
	if (C && !C->FindComponentByClass<UJinnHeroLook>())
	{
		UJinnHeroLook* Look = NewObject<UJinnHeroLook>(C, TEXT("HeroLook"));
		C->AddInstanceComponent(Look);
		Look->RegisterComponent();
	}
}
