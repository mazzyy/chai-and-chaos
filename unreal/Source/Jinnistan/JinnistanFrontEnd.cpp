// Front end of "Chai and Chaos": logo -> main menu (the owner's painted menu, clickable) -> New Game plays the two
// intro videos (Content/Movies/intro1.mp4 until he wakes up at 2.6 s, then intro2.mp4) -> Burns Road with a bike
// parked beside you. Continue / Load Game start at the last saved spot (Saved/jinn_save.txt, written every 10 s).
// Developer: travel to every place and pick any vehicle. Pictures: Content/Movies/chai_logo.png, chai_menu.png
// (staged as plain files; without them the menu draws its own buttons).
#include "JinnistanPlayerController.h"
#include "JinnistanBike.h"
#include "JinnistanHeli.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "FileMediaSource.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/PlatformFileManager.h"
#include "ImageUtils.h"
#include "MediaPlayer.h"
#include "MediaSoundComponent.h"
#include "MediaTexture.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Containers/Ticker.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
	FString MoviePath(const TCHAR* F) { return FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Movies") / F); }
	FString SavePath() { return FPaths::ProjectSavedDir() / TEXT("jinn_save.txt"); }
	constexpr float WakeUpAt = 2.6f;      // intro1: he wakes up here
	const FVector2D BurnsRoad(-291192.f, -152346.f);
	void Say(const FString& Msg, const FColor& Color) { if (GEngine) GEngine->AddOnScreenDebugMessage(-1, 5.f, Color, Msg); }
}

bool AJinnistanPlayerController::WantsFrontEnd() const
{
	const TCHAR* C = FCommandLine::Get();
	FString S;
	return !FParse::Value(C, TEXT("JinnPlace="), S) && !FParse::Value(C, TEXT("JinnAt="), S, false) && !FParse::Param(C, TEXT("JinnSkipMenu"));
}

void AJinnistanPlayerController::FrontShow(TSharedRef<SWidget> W)
{
	if (!GEngine || !GEngine->GameViewport) return;
	if (Front.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(Front.ToSharedRef());
	Front = SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor::Black).Padding(0.f)[W];
	GEngine->GameViewport->AddViewportWidgetContent(Front.ToSharedRef(), 50);
	FInputModeUIOnly M;
	SetInputMode(M);
	bShowMouseCursor = true;
}

void AJinnistanPlayerController::FrontClose()
{
	if (Front.IsValid() && GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(Front.ToSharedRef());
	Front.Reset();
	if (FrontTicker.IsValid()) { FTSTicker::GetCoreTicker().RemoveTicker(FrontTicker); FrontTicker.Reset(); }
	if (IntroPlayer) IntroPlayer->Close();
	SetPause(false);
	FInputModeGameOnly M;
	SetInputMode(M);
	bShowMouseCursor = false;
}

UTexture2D* AJinnistanPlayerController::FrontPicture(const TCHAR* File)
{
	const FString P = MoviePath(File);
	if (!FPaths::FileExists(P)) return nullptr;
	UTexture2D* T = FImageUtils::ImportFileAsTexture2D(P);
	if (T) FrontKeep.Add(T);
	return T;
}

void AJinnistanPlayerController::StartFrontEnd()
{
	SetPause(true);
	UTexture2D* Logo = FrontPicture(TEXT("chai_logo.png"));
	if (Logo)
	{
		LogoBrush.SetResourceObject(Logo);
		LogoBrush.ImageSize = FVector2D(Logo->GetSizeX(), Logo->GetSizeY());
		FrontShow(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)[ SNew(SBox).WidthOverride(900.f).HeightOverride(450.f)[ SNew(SImage).Image(&LogoBrush) ] ]);
	}
	else
		FrontShow(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)
			[ SNew(STextBlock).Text(FText::FromString(TEXT("CHAI and CHAOS"))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 54)).ColorAndOpacity(FLinearColor(1.f, 0.72f, 0.15f)) ]);
	TWeakObjectPtr<AJinnistanPlayerController> Self(this);
	float* Left = new float(3.0f);
	FrontTicker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, Left](float Dt)
	{
		*Left -= Dt;
		if (*Left > 0.f) return true;
		delete Left;
		if (AJinnistanPlayerController* PC = Self.Get()) { PC->FrontTicker.Reset(); PC->ShowMainMenu(); }
		return false;
	}));
}

void AJinnistanPlayerController::ShowMainMenu()
{
	TWeakObjectPtr<AJinnistanPlayerController> Self(this);
	UTexture2D* Pic = FrontPicture(TEXT("chai_menu.png"));
	const FSlateFontInfo Big = FCoreStyle::GetDefaultFontStyle("Bold", 22), Small = FCoreStyle::GetDefaultFontStyle("Regular", 12);
	struct FItem { const TCHAR* Name; const TCHAR* Sub; TFunction<void(AJinnistanPlayerController*)> Do; };
	TArray<FItem> Items = {
		{ TEXT("Continue"), TEXT("Resume your adventure"), [](AJinnistanPlayerController* PC) { PC->FrontContinue(); } },
		{ TEXT("New Game"), TEXT("Start a new journey"), [](AJinnistanPlayerController* PC) { PC->FrontNewGame(); } },
		{ TEXT("Load Game"), TEXT("Load a saved game"), [](AJinnistanPlayerController* PC) { PC->FrontContinue(); } },
		{ TEXT("Settings"), TEXT("Graphics, audio, controls"), [](AJinnistanPlayerController* PC) { PC->FrontClose(); PC->TravelTo(BurnsRoad); PC->OpenMenu(); } },
		{ TEXT("Credits"), TEXT("Meet the team"), [](AJinnistanPlayerController* PC) { PC->ShowCredits(); } },
		{ TEXT("Quit"), TEXT("Exit to desktop"), [](AJinnistanPlayerController* PC) { PC->ConsoleCommand(TEXT("quit")); } },
	};
	// the painted buttons of chai_menu.png (1024 x 576): left 68-318 px; tops 207, 264, 314, 363, 413, 463; 42 px tall
	const float Tops[] = { 207.f, 264.f, 314.f, 363.f, 413.f, 463.f };
	TSharedRef<SVerticalBox> Col = SNew(SVerticalBox);
	float Y = 0.f;
	for (int32 i = 0; i < Items.Num(); ++i)
	{
		Col->AddSlot().FillHeight((Tops[i] - Y) / 576.f)[ SNew(SSpacer) ];
		TFunction<void(AJinnistanPlayerController*)> Do = Items[i].Do;
		TSharedRef<SWidget> Face = Pic ? StaticCastSharedRef<SWidget>(SNew(SSpacer))
			: StaticCastSharedRef<SWidget>(SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ SNew(STextBlock).Text(FText::FromString(Items[i].Name)).Font(Big) ]
				+ SVerticalBox::Slot().AutoHeight()[ SNew(STextBlock).Text(FText::FromString(Items[i].Sub)).Font(Small).ColorAndOpacity(FLinearColor(.8f, .8f, .8f)) ]);
		Col->AddSlot().FillHeight(42.f / 576.f)
		[
			SNew(SButton).ButtonColorAndOpacity(Pic ? FLinearColor(1.f, 1.f, 1.f, 0.04f) : FLinearColor(0.15f, 0.12f, 0.08f, 0.9f)).VAlign(VAlign_Center)
			.OnClicked_Lambda([Self, Do]() { if (AJinnistanPlayerController* PC = Self.Get()) Do(PC); return FReply::Handled(); })[ Face ]
		];
		Y = Tops[i] + 42.f;
	}
	Col->AddSlot().FillHeight(12.f / 576.f)[ SNew(SSpacer) ];
	Col->AddSlot().FillHeight(38.f / 576.f)
	[
		SNew(SButton).ButtonColorAndOpacity(FLinearColor(0.85f, 0.55f, 0.1f, 0.95f)).HAlign(HAlign_Center).VAlign(VAlign_Center)
		.OnClicked_Lambda([Self]() { if (AJinnistanPlayerController* PC = Self.Get()) PC->ShowDeveloper(); return FReply::Handled(); })
		[ SNew(STextBlock).Text(FText::FromString(TEXT("Developer  -  places & vehicles"))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 15)) ]
	];
	Col->AddSlot().FillHeight(1.f - (Y + 50.f) / 576.f)[ SNew(SSpacer) ];
	if (Pic) { MenuBrush.SetResourceObject(Pic); MenuBrush.ImageSize = FVector2D(Pic->GetSizeX(), Pic->GetSizeY()); }
	FrontShow(SNew(SOverlay)
		+ SOverlay::Slot()[ Pic ? StaticCastSharedRef<SWidget>(SNew(SImage).Image(&MenuBrush)) : StaticCastSharedRef<SWidget>(SNew(SSpacer)) ]
		+ SOverlay::Slot()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(68.f / 1024.f)[ SNew(SSpacer) ]
			+ SHorizontalBox::Slot().FillWidth(250.f / 1024.f)[ Col ]
			+ SHorizontalBox::Slot().FillWidth(706.f / 1024.f)[ SNew(SSpacer) ]
		]);
}

void AJinnistanPlayerController::ShowCredits()
{
	TWeakObjectPtr<AJinnistanPlayerController> Self(this);
	FrontShow(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ SNew(STextBlock).Text(FText::FromString(TEXT("CHAI and CHAOS"))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 40)).ColorAndOpacity(FLinearColor(1.f, .72f, .15f)) ]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 16)
		[ SNew(STextBlock).Justification(ETextJustify::Center).Font(FCoreStyle::GetDefaultFontStyle("Regular", 16))
			.Text(FText::FromString(TEXT("Made in Pakistan with Unreal Engine 5\nMap data (c) OpenStreetMap contributors (ODbL)\nSounds: see CREDITS.md of the sound library (CC0 / CC BY)\nPlants: Poly Haven (CC0)"))) ]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[ SNew(SButton).OnClicked_Lambda([Self]() { if (AJinnistanPlayerController* PC = Self.Get()) PC->ShowMainMenu(); return FReply::Handled(); })
			[ SNew(STextBlock).Text(FText::FromString(TEXT("  Back  "))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 18)) ] ]
	]);
}

void AJinnistanPlayerController::ShowDeveloper()
{
	TWeakObjectPtr<AJinnistanPlayerController> Self(this);
	const FSlateFontInfo F = FCoreStyle::GetDefaultFontStyle("Regular", 15);
	auto Btn = [Self, F](const FString& L, TFunction<void(AJinnistanPlayerController*)> Do) -> TSharedRef<SWidget>
	{
		return SNew(SBox).Padding(3.f)[ SNew(SButton).HAlign(HAlign_Center).ContentPadding(FMargin(8.f, 6.f))
			.OnClicked_Lambda([Self, Do]() { if (AJinnistanPlayerController* PC = Self.Get()) Do(PC); return FReply::Handled(); })
			[ SNew(STextBlock).Text(FText::FromString(L)).Font(F) ] ];
	};
	TSharedRef<SUniformGridPanel> G = SNew(SUniformGridPanel);
	const TArray<TPair<FString, FVector2D>> P = PlaceList();
	for (int32 i = 0; i < P.Num(); ++i)
	{
		const FVector2D XY = P[i].Value;
		G->AddSlot(i % 3, i / 3)[ Btn(P[i].Key, [XY](AJinnistanPlayerController* PC) { PC->FrontClose(); PC->TravelTo(XY); }) ];
	}
	TSharedRef<SUniformGridPanel> V = SNew(SUniformGridPanel);
	V->AddSlot(0, 0)[ Btn(TEXT("Car"), [](AJinnistanPlayerController* PC) { PC->FrontClose(); PC->TravelTo(BurnsRoad); PC->DevVehicle = 1; }) ];
	V->AddSlot(1, 0)[ Btn(TEXT("Bike"), [](AJinnistanPlayerController* PC) { PC->FrontClose(); PC->TravelTo(BurnsRoad); PC->DevVehicle = 2; }) ];
	V->AddSlot(2, 0)[ Btn(TEXT("Helicopter"), [](AJinnistanPlayerController* PC) { PC->FrontClose(); PC->TravelTo(BurnsRoad); PC->DevVehicle = 3; }) ];
	FrontShow(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)[ SNew(SBox).WidthOverride(720.f)
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[ SNew(STextBlock).Text(FText::FromString(TEXT("DEVELOPER - travel anywhere"))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 20)).ColorAndOpacity(FLinearColor(1.f, .72f, .15f)) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)[ G ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)[ SNew(STextBlock).Text(FText::FromString(TEXT("VEHICLES (start at Burns Road in it; in game: Esc menu, E, H)"))).Font(FCoreStyle::GetDefaultFontStyle("Bold", 15)).ColorAndOpacity(FLinearColor(1.f, .72f, .15f)) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)[ V ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)[ Btn(TEXT("Back"), [](AJinnistanPlayerController* PC) { PC->ShowMainMenu(); }) ]
	] ]);
}

void AJinnistanPlayerController::FrontContinue()
{
	FString S;
	FVector At(BurnsRoad.X, BurnsRoad.Y, 0.f);
	if (FFileHelper::LoadFileToString(S, *SavePath()))
	{
		TArray<FString> P;
		S.ParseIntoArray(P, TEXT(","));
		if (P.Num() >= 2) At = FVector(FCString::Atof(*P[0]), FCString::Atof(*P[1]), 0.f);
	}
	FrontClose();
	TravelTo(FVector2D(At.X, At.Y));
}

void AJinnistanPlayerController::FrontNewGame()
{
	if (!IntroPlayer)
	{
		IntroPlayer = NewObject<UMediaPlayer>(this);
		IntroTexture = NewObject<UMediaTexture>(this);
		IntroTexture->SetMediaPlayer(IntroPlayer);
		IntroTexture->UpdateResource();
		IntroSound = NewObject<UMediaSoundComponent>(this);
		IntroSound->SetMediaPlayer(IntroPlayer);
		IntroSound->bIsUISound = true;
		IntroSound->RegisterComponent();
	}
	IntroBrush.SetResourceObject(IntroTexture);
	IntroBrush.ImageSize = FVector2D(1280.f, 720.f);
	FrontShow(SNew(SImage).Image(&IntroBrush));
	IntroStage = 1;
	IntroClock = 0.f;
	UFileMediaSource* Src = NewObject<UFileMediaSource>(this);
	Src->SetFilePath(MoviePath(TEXT("intro1.mp4")));
	IntroPlayer->PlayOnOpen = true;
	IntroPlayer->OpenSource(Src);
	IntroSound->Start();
	TWeakObjectPtr<AJinnistanPlayerController> Self(this);
	if (FrontTicker.IsValid()) FTSTicker::GetCoreTicker().RemoveTicker(FrontTicker);
	FrontTicker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float Dt)
	{
		AJinnistanPlayerController* PC = Self.Get();
		return PC ? PC->IntroTick(Dt) : false;
	}));
}

bool AJinnistanPlayerController::IntroTick(float Dt)
{
	IntroClock += Dt;
	const float T = IntroPlayer ? float(IntroPlayer->GetTime().GetTotalSeconds()) : 0.f;
	if (IntroStage == 1 && (T >= WakeUpAt || IntroClock > 8.f))
	{
		IntroStage = 2;
		IntroClock = 0.f;
		UFileMediaSource* Src = NewObject<UFileMediaSource>(this);
		Src->SetFilePath(MoviePath(TEXT("intro2.mp4")));
		IntroPlayer->OpenSource(Src);
		return true;
	}
	if (IntroStage == 2 && IntroClock > 1.f && (!IntroPlayer->IsPlaying() || T >= 9.35f || IntroClock > 14.f))
	{
		IntroStage = 0;
		FrontTicker.Reset();
		FrontClose();
		TravelTo(BurnsRoad);
		DevVehicle = 4;                                     // park a bike beside you once you stand on the street
		return false;
	}
	return true;
}

void AJinnistanPlayerController::FrontTickGame(float Dt)
{
	// vehicle asked for on the menu / the New Game bike: once the player stands on the street again
	if (DevVehicle && PendingWait < 0.f && TestClock > 1.f)
	{
		APawn* Me = GetPawn();
		const ACharacter* C = Cast<ACharacter>(Me);
		if (Me && (!C || C->GetCharacterMovement()->IsMovingOnGround()))
		{
			const int32 V = DevVehicle;
			DevVehicle = 0;
			if (V == 1) SpawnCar();
			else if (V == 2) SpawnBike();
			else if (V == 3) ToggleHeli();
			else if (V == 4)
			{
				FActorSpawnParameters SP;
				SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
				const FVector At = Me->GetActorLocation() + Me->GetActorRightVector() * 220.f + Me->GetActorForwardVector() * 120.f;
				GetWorld()->SpawnActor<AJinnistanBike>(At, FRotator(0.f, Me->GetActorRotation().Yaw + 70.f, 0.f), SP);
				Say(TEXT("Your bike is parked beside you: walk up to it and press E"), FColor::Cyan);
			}
		}
	}
	SaveClock += Dt;
	if (SaveClock > 10.f && !Front.IsValid() && !LastSafe.IsNearlyZero())
	{
		SaveClock = 0.f;
		FFileHelper::SaveStringToFile(FString::Printf(TEXT("%.0f,%.0f"), LastSafe.X, LastSafe.Y), *SavePath());
	}
}

bool AJinnistanPlayerController::MountParkedBike()
{
	APawn* Me = GetPawn();
	if (!Me || OnFoot) return false;
	for (TActorIterator<AJinnistanBike> It(GetWorld()); It; ++It)
	{
		AJinnistanBike* B = *It;
		if (B->GetController() || FVector::Dist(B->GetActorLocation(), Me->GetActorLocation()) > 400.f) continue;
		OnFoot = Me;
		OnFoot->SetActorHiddenInGame(true);
		OnFoot->SetActorEnableCollision(false);
		if (ACharacter* C = Cast<ACharacter>(OnFoot)) C->GetCharacterMovement()->DisableMovement();
		Possess(B);
		UseContexts(true);
		Say(TEXT("BIKE: W go   S brake   A/D steer   Shift faster   E = get off"), FColor::Cyan);
		return true;
	}
	return false;
}
