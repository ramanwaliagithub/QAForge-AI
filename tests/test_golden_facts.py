"""The golden dataset's answerable items are claims about ParaBank; these tests check them against the live app, so a changed app fails here and not silently in an evaluation.

`VERIFIED_BY` says which test checks each answerable item; a test at the bottom fails when an item has no entry, so a new item cannot be added unverified.
"""
import re
from pathlib import Path

from playwright.sync_api import expect

from evals.golden import load_dataset
from framework.pages import AccountsPage, RegisterPage, TransferPage

ROOT = Path(__file__).resolve().parent.parent
RIGHT_PANEL = "#rightPanel"


def _page_text(page, base_url, path):
    page.goto(f"{base_url}/{path}")
    expect(page.locator(RIGHT_PANEL)).to_be_visible()
    return page.locator(RIGHT_PANEL)


def test_a_new_customer_starts_with_one_account_holding_515_50(new_customer_page, base_url):
    overview = AccountsPage(new_customer_page, base_url).open()
    expect(overview.account_links).to_have_count(1)
    account_row = overview.accounts_table.get_by_role("row").filter(has=new_customer_page.get_by_role("link", name=re.compile(r"^\d+$")))
    expect(account_row).to_contain_text("$515.50")


def test_opening_an_account_needs_100_dollars_from_an_existing_account_and_offers_checking_and_savings(logged_in_page, base_url):
    panel = _page_text(logged_in_page, base_url, "openaccount.htm")
    expect(panel).to_contain_text("A minimum of $100.00 must be deposited into this account at time of opening")
    expect(panel).to_contain_text("choose an existing account to transfer funds")
    expect(panel.get_by_role("option", name="CHECKING")).to_have_count(1)
    expect(panel.get_by_role("option", name="SAVINGS")).to_have_count(1)


def test_a_transfer_between_own_accounts_ends_with_the_transfer_complete_heading(new_customer_page, base_url):
    transfer = TransferPage(new_customer_page, base_url).open()
    transfer.transfer("1")
    expect(transfer.success_heading).to_be_visible()


def test_find_transactions_offers_the_four_searches_and_the_date_format(logged_in_page, base_url):
    panel = _page_text(logged_in_page, base_url, "findtrans.htm")
    for label in ("Find by Transaction ID", "Find by Date", "Find by Date Range", "Find by Amount"):
        expect(panel).to_contain_text(label)
    expect(panel).to_contain_text("MM-DD-YYYY")


def test_update_profile_has_the_seven_contact_fields_and_no_username_or_password(logged_in_page, base_url):
    panel = _page_text(logged_in_page, base_url, "updateprofile.htm")
    for label in ("First Name", "Last Name", "Address", "City", "State", "Zip Code", "Phone #"):
        expect(panel).to_contain_text(label)
    expect(panel).not_to_contain_text(re.compile("username|password", re.I))


def test_request_loan_asks_for_amount_down_payment_and_account(logged_in_page, base_url):
    panel = _page_text(logged_in_page, base_url, "requestloan.htm")
    for label in ("Loan Amount", "Down Payment", "From account #"):
        expect(panel).to_contain_text(label)


def test_the_log_out_link_is_in_the_left_menu(logged_in_page, base_url):
    _page_text(logged_in_page, base_url, "overview.htm")
    expect(logged_in_page.locator("#leftPanel").get_by_role("link", name="Log Out")).to_be_visible()


def test_registration_asks_for_every_one_of_the_ten_details(page, base_url):
    register = RegisterPage(page, base_url).open()
    for field in RegisterPage.FIELDS.values():
        expect(register.page.locator(f"input[name='{field}']")).to_have_count(1)
    expect(register.page.locator("input[name='repeatedPassword']")).to_have_count(1)
    assert len(RegisterPage.FIELDS) == 10


VERIFIED_BY = {
    "min_savings_deposit": "test_opening_an_account_needs_100_dollars_from_an_existing_account_and_offers_checking_and_savings",
    "open_and_fund": "test_opening_an_account_needs_100_dollars_from_an_existing_account_and_offers_checking_and_savings",
    "new_customer_balance": "test_a_new_customer_starts_with_one_account_holding_515_50",
    "account_on_registration": "test_a_new_customer_starts_with_one_account_holding_515_50",
    "registration_details": "test_registration_asks_for_every_one_of_the_ten_details",
    "transfer_confirmation": "test_a_transfer_between_own_accounts_ends_with_the_transfer_complete_heading",
    "billpay_blank_phone": "tests/test_bill_pay.py::test_empty_submit_requires_every_field",
    "find_date_format": "test_find_transactions_offers_the_four_searches_and_the_date_format",
    "find_search_options": "test_find_transactions_offers_the_four_searches_and_the_date_format",
    "update_password": "test_update_profile_has_the_seven_contact_fields_and_no_username_or_password",
    "loan_fields": "test_request_loan_asks_for_amount_down_payment_and_account",
    "log_out_link": "test_the_log_out_link_is_in_the_left_menu",
}


def test_every_answerable_item_is_verified_by_a_test_that_exists():
    answerable = {i.id for i in load_dataset() if i.category == "answerable"}
    assert answerable == set(VERIFIED_BY), f"unverified: {sorted(answerable - set(VERIFIED_BY))}; stale: {sorted(set(VERIFIED_BY) - answerable)}"
    here = {name for name, obj in globals().items() if name.startswith("test_") and callable(obj)}
    for item_id, test in VERIFIED_BY.items():
        if "::" not in test:
            assert test in here, f"{item_id} points at {test}, which does not exist"
        else:
            path, name = test.split("::")
            assert f"def {name}(" in (ROOT / path).read_text(), f"{item_id} points at {test}, which does not exist"
