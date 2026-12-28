import { Link } from "react-router-dom";
import { formatBlogDate, type BlogBlock, type BlogPost as BlogPostModel } from "./posts";

function Block({ block, eager }: { block: BlogBlock; eager: boolean }) {
  if (typeof block === "string") return <p>{block}</p>;
  switch (block.type) {
    case "heading":
      return <h2 className="pt-6 text-xl">{block.text}</h2>;
    case "image":
      return (
        <img
          src={block.src}
          alt={block.alt}
          width={block.width}
          height={block.height}
          loading={eager ? "eager" : "lazy"}
          className="my-6 block h-auto w-full rounded-[16px]"
        />
      );
    case "table":
      return (
        <table className="my-6 w-full table-fixed border-collapse text-left text-base">
          <thead>
            <tr className="border-b border-line">
              {block.head.map((label) => (
                <th
                  key={label}
                  scope="col"
                  className="py-2 pr-4 align-bottom font-semibold text-c4"
                >
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map(([term, meaning]) => (
              <tr key={term} className="border-b border-line">
                <th scope="row" className="py-2 pr-4 align-top font-medium">
                  {term}
                </th>
                <td className="py-2 pr-4 align-top">{meaning}</td>
              </tr>
            ))}
          </tbody>
        </table>
      );
    case "note":
      return (
        <p className="mt-10 border-t border-line pt-4 text-sm">{block.text}</p>
      );
  }
}

export function BlogPost({ post }: { post: BlogPostModel }) {
  return (
    <article className="blog-content mx-auto max-w-3xl space-y-6">
      <header className="space-y-2">
        <p className="text-sm font-medium text-c4">{post.category}</p>
        <h1 className="text-2xl font-semibold">{post.title}</h1>
        <p>{post.excerpt}</p>
        <p className="text-sm">{post.topics}</p>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <time dateTime={post.publishedOn}>
            {formatBlogDate(post.publishedOn)}
          </time>
          <span className="inline-flex w-fit rounded-full bg-[var(--white)] px-2.5 py-0.5 text-[14px] font-medium text-c1">
            {post.readMinutes} min read
          </span>
        </div>
      </header>
      <div className="space-y-4">
        {post.body.map((block, index) => (
          <Block key={index} block={block} eager={index === 0} />
        ))}
      </div>
      <p>
        <Link to="/blog" className="text-c4 hover:underline">
          Back to blog
        </Link>
      </p>
    </article>
  );
}
