#include "matchoptions.hpp"

#include <algorithm>
#include <cmath>

#include "../../onthepitch/stadiumcatalog.hpp"
#include "../pagefactory.hpp"
#include "main.hpp"
#include "onthepitch/matchduration.hpp"
#include "utils/difficulty.hpp"
#include "utils/localization.hpp"

using namespace blunted;

namespace {

constexpr unsigned long kMenuSmokeAdvanceDelay_ms = 250;

bool MenuSmokeQuickMatchEnabled() {
  return GetConfiguration()->GetBool("menu_smoke_test_quick_match", false);
}

bool MenuSmokeFullMatchEnabled() {
  return GetConfiguration()->GetBool("menu_smoke_test_full_match", false);
}

bool MenuSmokeAutoQuickMatchEnabled() {
  return MenuSmokeQuickMatchEnabled() || MenuSmokeFullMatchEnabled();
}

}  // namespace

MatchOptionsPage::MatchOptionsPage(Gui2WindowManager* windowManager, const Gui2PageData& pageData)
    : Gui2Page(windowManager, pageData),
      buttonStart(nullptr),
      pageCreatedTime_ms(EnvironmentManager::GetInstance().GetTime_ms()),
      autoAdvanceTriggered(false) {
  Gui2Frame* frame = new Gui2Frame(windowManager, "matchoptions_frame", 25, 10, 50, 80, true);
  this->AddView(frame);
  frame->Show();

  Gui2Caption* header = new Gui2Caption(windowManager, "matchoptions_caption", 2, 2, 46, 3,
                                        TR("match_options_title"));
  frame->AddView(header);
  header->Show();

  Gui2Grid* grid = new Gui2Grid(windowManager, "matchoptions_grid", 2, 10, 46, 60);

  difficultySlider = new Gui2Slider(windowManager, "matchoptions_slider_difficulty", 0, 0, 46, 6,
                                    TR("match_difficulty"));
  difficultySlider->SetQuantization(5);
  difficultySlider->AddHelperValue(Vector3(80, 80, 250), TR("settings_factory_default"),
                                   _default_Difficulty);

  matchDurationSlider = new Gui2Slider(windowManager, "matchoptions_slider_matchduration", 0, 0, 46,
                                       6, TR("match_duration"));
  matchDurationSlider->SetQuantization(kMatchDurationSliderSteps);
  matchDurationSlider->AddHelperValue(Vector3(80, 80, 250), TR("settings_factory_default"),
                                      MatchDurationSliderFromMinutes(kDefaultMatchDurationMinutes));

  // Drawn match: play on to penalties (and optionally extra time first).
  knockoutButton = new Gui2Button(windowManager, "matchoptions_button_knockout", 0, 0, 46, 3.5,
                                  TR("match_knockout"));
  knockoutMode = std::clamp(GetConfiguration()->GetInt("match_knockout", 0), 0, 2);
  UpdateKnockoutCaption();
  knockoutButton->sig_OnClick.connect([this](...) {
    knockoutMode = (knockoutMode + 1) % 3;
    UpdateKnockoutCaption();
  });

  // Stadium: "random" or any stadium folder found (no fixed list).
  stadiumChoices.emplace_back(StadiumCatalog::kRandom, TR("match_stadium_random"));
  for (const auto& stadium : StadiumCatalog::List("."))
    stadiumChoices.emplace_back(stadium.id, stadium.name);
  const std::string savedStadium =
      GetConfiguration()->Get("match_stadium", StadiumCatalog::kDefaultStadium);
  for (std::size_t i = 0; i < stadiumChoices.size(); i++) {
    if (stadiumChoices[i].first == savedStadium)
      stadiumChoice = i;
  }
  stadiumButton = new Gui2Button(windowManager, "matchoptions_button_stadium", 0, 0, 46, 3.5,
                                 TR("match_stadium"));
  UpdateStadiumCaption();
  stadiumButton->sig_OnClick.connect([this](...) {
    stadiumChoice = (stadiumChoice + 1) % stadiumChoices.size();
    UpdateStadiumCaption();
  });

  buttonStart =
      new Gui2Button(windowManager, "matchoptions_button_start", 0, 0, 46, 3.5, TR("match_start"));
  Gui2Button* buttonBack =
      new Gui2Button(windowManager, "matchoptions_button_back", 0, 0, 46, 3.5, TR("action_back"));

  float difficulty = GetConfiguration()->GetReal("match_difficulty", _default_Difficulty);
  float matchDurationMinutes = kDefaultMatchDurationMinutes;
  if (GetConfiguration()->Exists("match_duration_minutes")) {
    matchDurationMinutes =
        GetConfiguration()->GetReal("match_duration_minutes", kDefaultMatchDurationMinutes);
  } else {
    matchDurationMinutes = MatchDurationMinutesFromLegacySlider(
        GetConfiguration()->GetReal("match_duration", _default_MatchDuration));
  }
  difficultySlider->SetValue(difficulty);
  matchDurationSlider->SetValue(MatchDurationSliderFromMinutes(matchDurationMinutes));

  UpdateDifficultyCaption();
  UpdateMatchDurationCaption();

  difficultySlider->sig_OnChange.connect([this](Gui2Slider*) { UpdateDifficultyCaption(); });
  matchDurationSlider->sig_OnChange.connect([this](Gui2Slider*) { UpdateMatchDurationCaption(); });

  grid->AddView(difficultySlider, 0, 0);
  grid->AddView(matchDurationSlider, 1, 0);
  grid->AddView(knockoutButton, 2, 0);
  grid->AddView(stadiumButton, 3, 0);
  grid->AddView(buttonStart, 4, 0);
  grid->AddView(buttonBack, 5, 0);
  grid->UpdateLayout(0.5);

  frame->AddView(grid);
  grid->Show();

  buttonStart->sig_OnClick.connect([this](...) { GoLoadingMatchPage(); });
  buttonBack->sig_OnClick.connect([this](...) { GoBack(); });

  buttonStart->SetFocus();

  this->Show();
}

MatchOptionsPage::~MatchOptionsPage() {}

void MatchOptionsPage::UpdateMatchDurationCaption() {
  const int minutes =
      static_cast<int>(std::round(MatchDurationMinutesFromSlider(matchDurationSlider->GetValue())));
  matchDurationSlider->SetCaption(TR("match_duration"));
  matchDurationSlider->SetValueText(TRF("match_duration_minutes_value", {std::to_string(minutes)}));
}

void MatchOptionsPage::UpdateKnockoutCaption() {
  static const char* kModeKeys[] = {"match_knockout_off", "match_knockout_penalties",
                                    "match_knockout_extratime"};
  knockoutButton->SetCaption(TR("match_knockout") + ": " + TR(kModeKeys[knockoutMode]));
}

void MatchOptionsPage::UpdateStadiumCaption() {
  stadiumButton->SetCaption(TR("match_stadium") + ": " + stadiumChoices[stadiumChoice].second);
}

void MatchOptionsPage::UpdateDifficultyCaption() {
  difficultySlider->SetCaption(TR("match_difficulty"));
  difficultySlider->SetValueText(GetDifficultyName(difficultySlider->GetValue()));
}

void MatchOptionsPage::Process() {
  Gui2Page::Process();

  if (!autoAdvanceTriggered && MenuSmokeAutoQuickMatchEnabled() &&
      EnvironmentManager::GetInstance().GetTime_ms() >=
          pageCreatedTime_ms + kMenuSmokeAdvanceDelay_ms) {
    autoAdvanceTriggered = true;
    printf("[menu-smoke] Match options confirmed, starting match load\n");
    GoLoadingMatchPage();
  }
}

void MatchOptionsPage::GoLoadingMatchPage() {
  GetConfiguration()->Set("match_difficulty", difficultySlider->GetValue());
  GetConfiguration()->SetInt("match_knockout", knockoutMode);
  GetConfiguration()->Set("match_stadium", stadiumChoices[stadiumChoice].first);
  GetConfiguration()->Set("match_duration_minutes",
                          MatchDurationMinutesFromSlider(matchDurationSlider->GetValue()));
  GetConfiguration()->SaveFile(GetConfigFilename());

  this->Exit();

  Properties properties;
  windowManager->GetPageFactory()->CreatePage((int)e_PageID_LoadingMatch, properties, 0);

  delete this;
}
