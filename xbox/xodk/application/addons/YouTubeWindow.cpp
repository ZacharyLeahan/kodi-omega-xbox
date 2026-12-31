// SPDX-License-Identifier: GPL-2.0-or-later
#include "YouTubeStream.h"
#include "AddonUI.h"
#include "AtomicFile.h"
#include "InvidiousApi.h"
#include "ServiceBroker.h"
#include "FileItem.h"
#include "filesystem/Directory.h"
#include "utils/URIUtils.h"
#include "filesystem/DirectoryCache.h"
#include "filesystem/File.h"
#include "filesystem/SpecialProtocol.h"
#include "guilib/GUIComponent.h"
#include "guilib/GUIKeyboardFactory.h"
#include "guilib/GUIWindow.h"
#include "guilib/GUIWindowManager.h"
#include "guilib/WindowIDs.h"
#include "input/actions/Action.h"
#include "input/actions/ActionIDs.h"
#include "utils/Variant.h"
#include <algorithm>
#include <future>
#include <map>

namespace KODI::Xbox::YouTube
{
namespace
{
namespace UI = AddonUI;
constexpr int windowId = WINDOW_HOME + 1142;

struct Shelf
{
  std::string title;
  Videos videos;
  int index{};
};

struct Page
{
  Shelf shelves[2];
  Channel channel;
  int row{}, button{};
  bool home{};
  int offset{}; // Search, related and channel pages show six results at a time.
};

std::string Profile()
{
  return CSpecialProtocol::TranslatePath("special://profile/");
}

class Browser final : public CGUIWindow
{
public:
  Browser() : CGUIWindow(windowId, "XboxYouTube.xml")
  {
    m_loadType = LOAD_EVERY_TIME;
    // Limit the thumbnail cache across restarts, including in portable profiles.
    const auto folder = CSpecialProtocol::TranslatePath("special://temp/");
    CFileItemList list;
    if (XFILE::CDirectory::GetDirectory(folder, list, ".jpg",
                                        XFILE::DIR_FLAG_NO_FILE_DIRS | XFILE::DIR_FLAG_BYPASS_CACHE))
      for (const auto& entry : list)
      {
        auto name = URIUtils::GetFileName(entry->GetPath());
        if (entry->m_bIsFolder || name.size() != 29 || !name.starts_with("yt-") ||
            !name.ends_with(".jpg") || name.substr(3, 22).find_first_not_of("0123456789abcdef") != name.npos)
          continue;
        std::string id;
        for (size_t i = 3; i < 25; i += 2)
          id += static_cast<char>(std::stoi(name.substr(i, 2), nullptr, 16));
        if (cache.size() < 48)
          cache[id] = entry->GetPath();
        else
          XFILE::CFile::Delete(entry->GetPath());
      }
  }

  bool Home()
  {
    profile = Profile();
    history.clear();
    revision = SubscriptionRevision();
    dirty = false;
    for (auto it = cache.begin(); it != cache.end();)
      if (it->second.empty())
        it = cache.erase(it);
      else
        ++it;
    Page home;
    home.home = true;
    home.shelves[0].title = "From your channels";
    home.shelves[1].title = "Trending in Gaming";
    if (!UI::Run("YouTube", "Loading your channels and Gaming...", [&](const auto& cancel, auto& progress) {
          try
          {
            home.shelves[0].videos = Feed(Subscriptions(), &cancel);
          }
          catch (const std::exception&)
          {
            home.shelves[0].title += "  /  Unavailable";
          }
          progress = 70;
          if (!cancel)
          {
            try { home.shelves[1].videos = Gaming(); }
            catch (const std::exception&) { home.shelves[1].title += "  /  Unavailable"; }
          }
        }))
      return false;
    if (home.shelves[0].videos.empty())
    {
      if (home.shelves[0].title == "From your channels")
        home.shelves[0].title = "Search for videos and open a channel to subscribe";
      home.row = home.shelves[1].videos.empty() ? -1 : 1;
    }
    page = std::move(home);
    return true;
  }

  void OnInitWindow() override
  {
    CGUIWindow::OnInitWindow();
    if (profile != Profile())
    {
      history.clear();
      page = {};
      page.row = -1;
    }
    RenderPage();
  }

  bool OnBack(int action) override
  {
    if (history.empty())
      return CGUIWindow::OnBack(action);
    page = std::move(history.back());
    history.pop_back();
    following = !page.channel.id.empty() && Following();
    if (page.home && dirty)
      Home();
    RenderPage();
    return true;
  }

  bool OnAction(const CAction& action) override
  {
    try
    {
      return Navigate(action.GetID()) || CGUIWindow::OnAction(action);
    }
    catch (const std::exception& e)
    {
      UI::Notice("YouTube", e.what());
      return true;
    }
  }

  // Only the six visible cards are requested. One outstanding download, no GUI
  // access from the worker and no stale assignment when the user changes pages.
  void FrameMove() override
  {
    if (revision != SubscriptionRevision())
    {
      revision = SubscriptionRevision();
      dirty = true;
      if (!page.channel.id.empty())
      {
        try { following = Following(); }
        catch (const std::exception&) { return; }
        RenderPage();
      }
    }
    if (art.valid())
    {
      if (art.wait_for(std::chrono::milliseconds(0)) != std::future_status::ready)
        return;
      std::string path;
      try { path = art.get(); }
      catch (const std::exception&) {}
      cache[loading] = path;
      if (cache.size() > 48)
      {
        auto old = cache.begin();
        while (old != cache.end() && std::find(ids, ids + 6, old->first) != ids + 6)
          ++old;
        if (old != cache.end())
        {
          if (!old->second.empty())
            XFILE::CFile::Delete(old->second);
          cache.erase(old);
        }
      }
      for (int i = 0; i < 6; ++i)
        if (ids[i] == loading)
          Put("art" + std::to_string(i), path);
    }
    for (int i = 0; i < 6; ++i)
    {
      if (ids[i].empty() || cache.count(ids[i]))
        continue;
      loading = ids[i];
      // Hex keys preserve case-sensitive video IDs on FATX.
      std::string key;
      for (unsigned char c : loading)
      {
        constexpr char hex[] = "0123456789abcdef";
        key += hex[c >> 4];
        key += hex[c & 15];
      }
      auto path = CSpecialProtocol::TranslatePath("special://temp/yt-" + key + ".jpg");
      SearchResult video;
      video.id = loading;
      art = std::async(std::launch::async, [path, video] {
        if (XFILE::CFile::Exists(path))
          return path;
        auto bytes = UI::Get(video.Thumbnail(), 96 * 1024);
        if (bytes.starts_with("\xff\xd8") && AtomicFile::WriteAtomic(path, bytes))
        {
          // The kernel rename bypasses CFile. Make the new JPEG visible to the texture loader.
          g_directoryCache.AddFile(path);
          return path;
        }
        return std::string{};
      });
      break;
    }
  }

private:
  Page page;
  unsigned revision{};
  std::vector<Page> history;
  bool dirty{}, following{};
  std::future<std::string> art;
  std::string profile, loading, ids[6];
  std::map<std::string, std::string> cache;

  void Put(const std::string& key, const std::string& value)
  {
    SetProperty("yt" + key, CVariant{value});
  }

  bool Following()
  {
    auto channels = Subscriptions();
    return std::any_of(channels.begin(), channels.end(),
                       [&](auto& c) { return c.id == page.channel.id; });
  }

  void RenderPage()
  {
    int focus = page.button + 6;
    Put("follow", page.channel.id.empty() ? "" : following ? "Unsubscribe" : "Subscribe");
    for (int row = 0; row < 2; ++row)
    {
      const auto& shelf = page.shelves[page.home ? row : 0];
      const int count = static_cast<int>(shelf.videos.size());
      const int first = page.home ? std::max(0, shelf.index - 2) : page.offset + 3 * row;
      if (page.row == row)
        focus = row * 3 + shelf.index - first;
      const auto suffix = std::to_string(row);
      if (!page.home && row == 1)
      {
        Put("shelf1", count > 3 ? "More videos" : "");
        Put("count1", "");
      }
      else
      {
        Put("shelf" + suffix, shelf.title);
        Put("count" + suffix, count ? std::to_string(shelf.index + 1) + " / " +
                                     std::to_string(count) : "");
      }
      for (int col = 0; col < 3; ++col)
      {
        const int slot = row * 3 + col;
        auto n = std::to_string(slot);
        SearchResult v;
        if (first + col < count)
          v = shelf.videos[first + col];
        ids[slot] = v.id;
        Put("art" + n, cache.count(v.id) ? cache.at(v.id) : "");
        Put("title" + n, v.title);
        Put("time" + n, v.duration);
        Put("author" + n, v.channel);
      }
    }
    Put("focus", std::to_string(focus));
  }

  void Open(std::string title, Channel channel, const std::string& related = {})
  {
    Page next;
    auto& top = next.shelves[0];
    if (!UI::Run("YouTube", "Loading videos...", [&](const auto&, auto&) {
          if (!channel.id.empty())
          {
            top.videos = Uploads(channel);
            next.channel = channel;
            top.title = channel.name;
          }
          else if (!related.empty())
          {
            top.videos = Related(related);
            top.title = "Related to  /  " + title;
          }
          else
          {
            top.videos = FindVideos(title);
            top.title = "Search  /  " + Invidious::Label(title);
          }
        }))
      return;
    if (top.videos.empty())
    {
      UI::Notice("YouTube", "No videos found.");
      return;
    }
    if (history.size() >= 8)
      history.erase(history.begin() + 1);
    history.push_back(std::move(page));
    page = std::move(next);
    following = !page.channel.id.empty() && Following();
  }

  void Header()
  {
    if (page.button == 0)
    {
      std::string query;
      if (CGUIKeyboardFactory::ShowAndGetInput(query, CVariant{"Search YouTube"}, false) &&
          !query.empty())
      {
        if (query.size() <= 200)
          Open(query, {});
        else
          UI::Notice("YouTube", "Try a shorter search.");
      }
    }
    else if (page.button == 1)
    {
      auto channels = Subscriptions();
      std::vector<std::string> labels;
      for (auto& c : channels)
        labels.push_back(c.name);
      if (labels.empty())
        UI::Notice("YouTube", "Open a video's channel to subscribe on this Xbox.");
      else
      {
        int pick = UI::Choose("Your channels", labels);
        if (pick >= 0)
          Open({}, channels.at(pick));
      }
    }
    else
    {
      SetSubscription(page.channel, !following);
      following = !following;
      dirty = true;
    }
  }

  bool Navigate(int id)
  {
    if (!page.home && page.row != -1 &&
        (id == ACTION_MOVE_DOWN || id == ACTION_MOVE_UP ||
         id == ACTION_MOVE_LEFT || id == ACTION_MOVE_RIGHT))
    {
      auto& grid = page.shelves[0];
      int last = static_cast<int>(grid.videos.size()) - 1;
      if (id == ACTION_MOVE_UP && grid.index < 3)
      {
        page.row = -1;
        page.button = page.channel.id.empty() ? 0 : 2;
      }
      else
      {
        int step = id == ACTION_MOVE_UP ? -3 : id == ACTION_MOVE_DOWN ? 3 :
                   id == ACTION_MOVE_LEFT ? -1 : 1;
        grid.index = std::clamp(grid.index + step, 0, last);
        if (grid.index < page.offset)
          page.offset -= 3;
        else if (grid.index >= page.offset + 6)
          page.offset += 3;
        page.row = (grid.index - page.offset) / 3;
      }
    }
    else if (id == ACTION_MOVE_DOWN || id == ACTION_MOVE_UP)
    {
      int step = id == ACTION_MOVE_DOWN ? 1 : -1;
      int target = page.row + step;
      while (target >= 0 && target <= 1 && page.shelves[target].videos.empty())
        target += step;
      if (target >= -1 && target <= 1)
      {
        page.row = target;
        if (target == -1)
          page.button = page.channel.id.empty() ? 0 : 2;
      }
    }
    else if (id == ACTION_MOVE_LEFT || id == ACTION_MOVE_RIGHT)
    {
      int step = id == ACTION_MOVE_RIGHT ? 1 : -1;
      if (page.row == -1)
        page.button = std::clamp(page.button + step, 0, page.channel.id.empty() ? 1 : 2);
      else
      {
        auto& shelf = page.shelves[page.row];
        shelf.index = std::clamp(shelf.index + step, 0, int(shelf.videos.size()) - 1);
      }
    }
    else if (page.row == -1 && id == ACTION_SELECT_ITEM)
      Header();
    else if (page.row >= 0)
    {
      auto& shelf = page.shelves[page.home ? page.row : 0];
      auto video = shelf.videos.at(shelf.index);
      if (id == ACTION_CONTEXT_MENU)
      {
        int choice = UI::Choose("YouTube", {"View channel", "Related videos"});
        if (choice < 0)
          return true;
        id = choice == 0 ? ACTION_SHOW_GUI : ACTION_QUEUE_ITEM;
      }
      if (id == ACTION_SHOW_GUI)
      {
        if (video.channelId.empty())
          UI::Notice("YouTube", "Channel unavailable for this video.");
        else
          Open({}, {video.channelId, video.channel});
      }
      else if (id == ACTION_QUEUE_ITEM)
        Open(video.title, {}, video.id);
      else if (id == ACTION_SELECT_ITEM || id == ACTION_PLAYER_PLAY)
        Play(video);
      else
        return false;
    }
    else
      return false;
    RenderPage();
    return true;
  }
};
} // namespace

void Browse()
{
  auto& manager = CServiceBroker::GetGUI()->GetWindowManager();
  auto* window = manager.GetWindow<Browser>(windowId);
  if (!window)
  {
    if (manager.GetWindow(windowId))
      return;
    window = new Browser();
    manager.AddCustomWindow(window);
  }
  if (window->Home())
    manager.ActivateWindow(windowId);
}
} // namespace KODI::Xbox::YouTube
