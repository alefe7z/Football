#include "teamkitmenu.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <chrono>
#include <filesystem>
#include <memory>

#include <SDL2/SDL_image.h>

#include "../data/importedkit.hpp"
#include "../main.hpp"
#include "utils/database.hpp"
#include "utils/gui2/widgets/frame.hpp"
#include "utils/gui2/widgets/image.hpp"
#include "utils/gui2/widgets/pulldown.hpp"
#include "utils/localization.hpp"

using namespace blunted;

namespace {

class KitChoice : public Gui2Pulldown {
public:
  using Gui2Pulldown::Gui2Pulldown;

  void OnGainFocus() override { pulldownButton->SetFocus(); }
};

constexpr const char* kImportFolder = "import_uniformes";

const char* ImportKit(const std::filesystem::path& source, int team, int slot) {
  std::unique_ptr<SDL_RWops, decltype(&SDL_FreeRW)> input(
      SDL_RWFromFile(source.u8string().c_str(), "rb"), SDL_FreeRW);
  if (!input || !IMG_isPNG(input.get()))
    return "kit_import_invalid";
  // IHDR comes immediately after the PNG signature. Check dimensions before decoding.
  std::array<Uint8, 24> header{};
  if (SDL_RWread(input.get(), header.data(), 1, header.size()) != header.size() ||
      header[12] != 'I' || header[13] != 'H' || header[14] != 'D' || header[15] != 'R' ||
      header[16] != 0 || header[17] != 0 || header[18] != 4 || header[19] != 0 || header[20] != 0 ||
      header[21] != 0 || header[22] != 4 || header[23] != 0 ||
      SDL_RWseek(input.get(), 0, RW_SEEK_SET) != 0)
    return "kit_import_invalid";
  std::unique_ptr<SDL_Surface, decltype(&SDL_FreeSurface)> image(IMG_LoadPNG_RW(input.get()),
                                                                 SDL_FreeSurface);
  if (!image || image->w != 1024 || image->h != 1024)
    return "kit_import_invalid";

  try {
    const auto directory = importedkit::Slot(team, slot);
    std::filesystem::create_directories(directory);
    const auto revision =
        std::to_string(std::chrono::system_clock::now().time_since_epoch().count());
    const auto texture = directory / ("custom-" + std::to_string(team) + "-" +
                                      std::to_string(slot) + "-" + revision + ".png");
    if (IMG_SavePNG(image.get(), texture.string().c_str()) != 0)
      return "kit_import_io";
    const auto pending = directory / ("pending-" + revision);
    std::ofstream marker(pending);
    marker << revision << '\n';
    marker.close();
    if (!marker)
      return "kit_import_io";
    std::filesystem::rename(pending, directory / "current");
  } catch (const std::filesystem::filesystem_error&) {
    return "kit_import_io";
  }
  return "kit_import_saved";
}

}  // namespace

TeamKitMenu::TeamKitMenu(Gui2WindowManager* manager, const Gui2PageData& data)
    : Gui2Page(manager, data) {
  auto* panel = new Gui2Frame(manager, "kit_panel", 12, 12, 76, 76, true);
  AddView(panel);
  panel->Show();

  auto addCaption = [&](const char* id, float x, float y, float w, const std::string& text) {
    auto* caption = new Gui2Caption(manager, id, x, y, w, 3, text);
    panel->AddView(caption);
    caption->Show();
    return caption;
  };
  addCaption("kit_title", 3, 3, 68, TR("kit_import_menu"));
  addCaption("kit_instructions", 3, 9, 68, TR("kit_import_instructions"));

  auto* grid = new Gui2Grid(manager, "kit_actions", 3, 15, 37, 52);
  panel->AddView(grid);
  auto* clubs = new KitChoice(manager, "kit_club", 0, 0, 36, 4);
  Database catalog;
  catalog.Load("databases/default/database.sqlite");
  auto teams = catalog.Query("SELECT id, name FROM teams ORDER BY name, id");
  for (const auto& row : teams->data)
    clubs->AddEntry(row[1], row[0]);
  if (!teams->data.empty())
    clubs->SetSelected(0);
  else
    clubs->AddEntry(TR("teamselect_none_team"), "");
  auto* slots = new KitChoice(manager, "kit_slot", 0, 0, 36, 4);
  slots->AddEntry(TR("kit_import_home"), "1");
  slots->AddEntry(TR("kit_import_away"), "2");
  slots->SetSelected(0);
  auto* back = new Gui2Button(manager, "kit_back", 0, 0, 36, 4, TR("action_back"));
  back->sig_OnClick.connect([this](auto*) { GoBack(); });

  grid->AddView(clubs, 0, 0);
  grid->AddView(slots, 1, 0);
  grid->AddView(back, 4, 0);
  auto* status = addCaption("kit_status", 3, 70, 70, "");
  const float width = manager->GetWidthPercentForHeight(42, 1);
  auto* preview = new Gui2Image(manager, "kit_preview", 46, 19, width, 42);
  panel->AddView(preview);
  preview->LoadImage("databases/default/template_kit.png");
  preview->Show();

  std::error_code error;
  std::filesystem::create_directories(kImportFolder, error);
  if (!error) {
    auto* files = new KitChoice(manager, "kit_files", 0, 0, 36, 4);
    std::vector<std::string> pngs;
    for (std::filesystem::directory_iterator it(kImportFolder, error), end; !error && it != end;
         it.increment(error)) {
      auto extension = it->path().extension().u8string();
      std::transform(extension.begin(), extension.end(), extension.begin(),
                     [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
      std::error_code typeError;
      if (extension == ".png" && it->is_regular_file(typeError))
        pngs.push_back(it->path().filename().u8string());
    }
    std::sort(pngs.begin(), pngs.end());
    files->AddEntry(TR("kit_import_file"), "");
    for (const auto& filename : pngs)
      files->AddEntry(filename, filename);
    grid->AddView(files, 2, 0);
    auto* import = new Gui2Button(manager, "kit_apply", 0, 0, 36, 4, TR("kit_import_apply"));
    grid->AddView(import, 3, 0);
    import->SetActive(!pngs.empty() && !teams->data.empty());
    import->sig_OnClick.connect([clubs, slots, files, status, preview](auto*) {
      const auto filename = files->GetSelected();
      if (filename.empty()) {
        status->SetCaption(TR("kit_import_file"));
        return;
      }
      const int club = atoi(clubs->GetSelected().c_str());
      const int slot = atoi(slots->GetSelected().c_str());
      const auto source = std::filesystem::path(kImportFolder) / std::filesystem::u8path(filename);
      const std::string result = ImportKit(source, club, slot);
      status->SetCaption(TR(result));
      if (result == "kit_import_saved")
        preview->LoadImage(importedkit::Find(club, slot));
    });
    if (error)
      status->SetCaption(TR("kit_import_io"));
  } else {
    status->SetCaption(TR("kit_import_io"));
  }
  grid->UpdateLayout(0.6);
  grid->Show();
  Show();
  grid->SetFocus();
}
