// react-markdown is published in a format that this version of Jest can't read,
// so the tests show the text as it is.
export default function ReactMarkdown({children}) {
    return <div>{children}</div>;
}
