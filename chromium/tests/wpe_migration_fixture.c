#include "browser-profile-store.h"
#include <stdio.h>

int main(int argc, char **argv)
{
    if (argc != 3) return 2;
    GError *error = NULL;
    BrowserProfileStore *store = browser_profile_store_open(argv[1], argv[2], NULL, NULL, &error);
    g_assert_no_error(error);
    g_assert_nonnull(store);
    BrowserProfile profile = {0};
    g_assert_true(browser_profile_store_create_profile(store, "迁移用户", &profile, &error));
    g_assert_true(browser_profile_store_set_active_profile(store, profile.id, &error));
    g_assert_true(browser_profile_store_set_home_url(store, profile.id, "https://example.com/", &error));
    GPtrArray *tabs = g_ptr_array_new_with_free_func((GDestroyNotify)browser_stored_tab_free);
    for (guint i = 0; i < 4; ++i) {
        BrowserStoredTab *tab = g_new0(BrowserStoredTab, 1);
        tab->logical_id = i + 1;
        tab->url = g_strdup_printf("https://example.com/tab%u", i);
        tab->title = g_strdup_printf("标签 %u", i);
        tab->active = i == 2;
        tab->back = g_ptr_array_new_with_free_func(g_free);
        tab->forward = g_ptr_array_new_with_free_func(g_free);
        g_ptr_array_add(tab->back, g_strdup("https://example.com/back"));
        g_ptr_array_add(tab->forward, g_strdup("https://example.com/forward"));
        g_ptr_array_add(tabs, tab);
    }
    g_assert_true(browser_profile_store_save_tabs(store, profile.id, tabs, 9, &error));
    gboolean added;
    g_assert_true(browser_profile_store_toggle_bookmark(store, profile.id, "https://example.com/bookmark", "收藏", &added, &error));
    g_assert_cmpint(browser_profile_store_record_visit(store, profile.id, "https://example.com/visit", "历史", &error), >, 0);
    g_assert_no_error(error);
    // Keep the WAL owner alive while the new implementation imports it.
    puts("READY");
    fflush(stdout);
    (void)getchar();
    g_ptr_array_unref(tabs);
    browser_profile_clear(&profile);
    browser_profile_store_close(store);
    return 0;
}
