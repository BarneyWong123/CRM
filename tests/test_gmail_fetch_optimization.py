import unittest
from unittest.mock import MagicMock, patch
import sys
import os

# Add parent directory to path to import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gmail_client import GmailClient

class TestGmailFetchPerformance(unittest.TestCase):
    def setUp(self):
        # Patch Config
        self.config_patcher = patch('gmail_client.Config')
        self.mock_config = self.config_patcher.start()
        self.mock_config.GMAIL_EMAIL = 'test@example.com'
        self.mock_config.GMAIL_APP_PASSWORD = 'password'
        self.mock_config.IMAP_SERVER = 'imap.gmail.com'
        self.mock_config.IMAP_PORT = 993
        self.mock_config.EMAIL_LABEL = 'CRM'

        # Patch IMAP4_SSL
        self.imap_patcher = patch('gmail_client.imaplib.IMAP4_SSL')
        self.mock_imap_cls = self.imap_patcher.start()
        self.mock_imap = self.mock_imap_cls.return_value
        self.mock_imap.login.return_value = ('OK', [b'Logged in'])
        self.mock_imap.select.return_value = ('OK', [b'10'])

        # Simulate 10 emails
        email_ids = [str(i).encode() for i in range(1, 11)]
        self.mock_imap.search.return_value = ('OK', [b' '.join(email_ids)])

        # Simulate fetch response
        self.dummy_email = (
            b'Message-ID: <test@example.com>\r\n'
            b'Subject: Test\r\n'
            b'From: sender@example.com\r\n'
            b'Content-Type: multipart/mixed; boundary="boundary"\r\n'
            b'\r\n'
            b'--boundary\r\n'
            b'Content-Type: text/plain\r\n'
            b'\r\n'
            b'Body\r\n'
            b'--boundary--\r\n'
        )
        # Note: In the real implementation, we call fetch twice per email if not skipped.
        # Once for header, once for body.
        # The mock needs to return appropriate data for both calls.
        # The code calls:
        # 1. fetch(id, '(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID)])')
        # 2. fetch(id, '(RFC822)')

        # We can set side_effect to return different values based on args, or just return something that works for both parsing.
        # If we return the full email for both, header parsing will extract Message-ID correctly (as it ignores body).
        # RFC822 parsing will also work.
        # So using the same return value is fine for functionality, but we must ensure the structure matches what imap returns.

        # IMAP fetch returns a list of tuples or bytes.
        # For header fetch: [('1 (BODY.PEEK...)', b'Message-ID: ...'), b')']
        # For RFC822: [('1 (RFC822 ...)', b'Whole content'), b')']

        # My code does:
        # header_data[0][1] -> gets bytes.
        # msg_data[0][1] -> gets bytes.

        # So if I return a list where [0][1] is the byte content, it should work for both.
        self.mock_imap.fetch.return_value = ('OK', [(b'1 (FETCH)', self.dummy_email), b')'])

    def tearDown(self):
        self.config_patcher.stop()
        self.imap_patcher.stop()

    def test_fetch_skipped_for_processed(self):
        client = GmailClient()

        # Simulate that the common Message-ID is already processed.
        processed_ids = {'<test@example.com>'}

        client.fetch_emails_with_attachments(processed_ids=processed_ids)

        # Count how many times fetch was called with RFC822
        fetch_calls = self.mock_imap.fetch.call_args_list
        rfc822_calls = [call for call in fetch_calls if '(RFC822)' in call[0][1]]
        header_calls = [call for call in fetch_calls if 'BODY.PEEK' in call[0][1]]

        print(f"\nOptimized Performance Measurement (All Processed):")
        print(f"Total emails checked: 10")
        print(f"Header only fetches: {len(header_calls)}")
        print(f"Full body fetches (RFC822): {len(rfc822_calls)}")

        # We expect 10 header fetches (to check ID)
        self.assertEqual(len(header_calls), 10)
        # And 0 full fetches because the ID is "processed"
        self.assertEqual(len(rfc822_calls), 0)

    def test_fetch_new_emails(self):
        client = GmailClient()

        # Simulate that NO emails are processed
        processed_ids = set()

        client.fetch_emails_with_attachments(processed_ids=processed_ids)

        # Count how many times fetch was called with RFC822
        fetch_calls = self.mock_imap.fetch.call_args_list
        rfc822_calls = [call for call in fetch_calls if '(RFC822)' in call[0][1]]
        header_calls = [call for call in fetch_calls if 'BODY.PEEK' in call[0][1]]

        print(f"\nCorrectness Check (New Emails):")
        print(f"Total emails checked: 10")
        print(f"Header only fetches: {len(header_calls)}")
        print(f"Full body fetches (RFC822): {len(rfc822_calls)}")

        # We expect 10 header fetches (to check ID)
        self.assertEqual(len(header_calls), 10)
        # And 10 full fetches because none were processed
        self.assertEqual(len(rfc822_calls), 10)

if __name__ == '__main__':
    unittest.main()
